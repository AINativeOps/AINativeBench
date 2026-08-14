#!/usr/bin/env python3
"""
轨迹评分引擎 — V1(原始含LLM) / V2(纯AT) / V3(宽松LLM) 三种模式。
"""
import json, re, statistics
from typing import List, Dict, Optional, Tuple
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class TrajectoryNode:
    type: str
    name: str
    parent: Optional[str] = None
    index: int = 0


@dataclass
class GTStep:
    type: str
    name_pattern: str
    parent_pattern: Optional[str] = None


@dataclass
class SixMetricsResult:
    exact_match: bool = False
    in_order_coverage: float = 0.0
    any_order_coverage: float = 0.0
    precision: float = 0.0
    recall: float = 0.0
    single_tool_use: float = 0.0
    exact_score: float = 0.0
    in_order_score: float = 0.0
    any_order_score: float = 0.0
    precision_score: float = 0.0
    recall_score: float = 0.0
    single_tool_score: float = 0.0
    trajectory_score: float = 0.0
    react_discipline: float = 0.0
    tp: int = 0
    fp: int = 0
    fn: int = 0

    def to_dict(self) -> Dict:
        return {
            "exact_match": self.exact_match,
            "in_order": round(self.in_order_score, 2),
            "any_order": round(self.any_order_score, 2),
            "precision": round(self.precision_score, 2),
            "recall": round(self.recall_score, 2),
            "single_tool": round(self.single_tool_score, 2),
            "react_discipline": round(self.react_discipline, 2),
            "trajectory_score": round(self.trajectory_score, 2),
            "tp": self.tp, "fp": self.fp, "fn": self.fn,
        }


A2A_NOISE_PREFIXES = (
    'a2a.server.events.event_queue.',
    'a2a.server.events.in_memory_queue_manager.',
    'a2a.server.events.event_consumer.',
    'a2a.server.request_handlers.',
)


def extract_nodes(trace_path: Path, filter_noise: bool = True,
                  skip_llm: bool = False) -> List[TrajectoryNode]:
    """从 langfuse_trace.json 提取节点序列。skip_llm=True 时跳过 LLM 节点(V2模式)"""
    with open(trace_path) as f:
        data = json.load(f)
    observations = data.get('observations', [])
    id_to_obs = {obs['id']: obs for obs in observations}
    parent_map = {}
    for obs in observations:
        pid = obs.get('parentObservationId')
        if pid: parent_map[obs['id']] = pid

    nodes = []
    for obs in observations:
        name = obs.get('name', '')
        if filter_noise and any(name.startswith(p) for p in A2A_NOISE_PREFIXES):
            continue
        t = obs.get('type', '')
        if skip_llm and t == 'GENERATION':
            continue

        parent_name = None
        pid = parent_map.get(obs['id'])
        while pid:
            p = id_to_obs.get(pid)
            if p and not any(p.get('name','').startswith(x) for x in A2A_NOISE_PREFIXES):
                parent_name = p.get('name', '')
                break
            pid = parent_map.get(pid) if pid else None

        if t == 'AGENT':
            nodes.append(TrajectoryNode(type='AGENT', name=name, parent=parent_name, index=len(nodes)))
        elif t == 'TOOL':
            nodes.append(TrajectoryNode(type='TOOL', name=name.replace('._use','').replace('._run',''),
                                        parent=parent_name, index=len(nodes)))
        elif t == 'GENERATION':
            nodes.append(TrajectoryNode(type='LLM', name=obs.get('model',''), parent=parent_name, index=len(nodes)))
    return nodes


class TrajectoryScorer:
    """六项标准轨迹指标评分器，支持三种模式"""

    def __init__(self, config: Optional[Dict] = None, mode: str = 'v2'):
        cfg = config or {}
        self.matching = cfg.get('matching', {})
        self.weights = cfg.get('weights', {
            'in_order': 0.30, 'precision': 0.20, 'recall': 0.20,
            'any_order': 0.10, 'exact': 0.10, 'single_tool': 0.10,
        })
        self.mode = mode  # 'v1'=exact LLM, 'v2'=skip LLM, 'v3'=loose LLM
        self._name_cfg = self.matching.get('name_match', {})
        self._parent_cfg = self.matching.get('parent_constraint', {})

    def match_node(self, node: TrajectoryNode, gt: GTStep) -> bool:
        if node.type != gt.type:
            return False
        node_name = node.name
        pattern = gt.name_pattern
        if not self._name_cfg.get('case_sensitive', False):
            node_name = node_name.lower()
            pattern = pattern.lower()
        if self._name_cfg.get('whitespace_normalize', True):
            node_name = ' '.join(node_name.split())
            pattern = ' '.join(pattern.split())
        if pattern:
            if self._name_cfg.get('partial_match', True):
                if pattern not in node_name: return False
            elif node_name != pattern: return False
        if self._parent_cfg.get('enabled', False) and gt.parent_pattern:
            if not node.parent: return False
            pc = node.parent; pp = gt.parent_pattern
            if not self._name_cfg.get('case_sensitive', False):
                pc = pc.lower(); pp = pp.lower()
            if pp not in pc: return False
        return True

    def _lcs(self, gt: List[GTStep], pred: List[TrajectoryNode]) -> List[int]:
        n, m = len(gt), len(pred)
        if n == 0 or m == 0: return []
        dp = [[0]*(m+1) for _ in range(n+1)]
        for i in range(1, n+1):
            for j in range(1, m+1):
                if self.match_node(pred[j-1], gt[i-1]):
                    dp[i][j] = dp[i-1][j-1] + 1
                else:
                    dp[i][j] = max(dp[i-1][j], dp[i][j-1])
        indices = []
        i, j = n, m
        while i > 0 and j > 0:
            if self.match_node(pred[j-1], gt[i-1]):
                indices.append(j-1); i -= 1; j -= 1
            elif dp[i-1][j] > dp[i][j-1]: i -= 1
            else: j -= 1
        return sorted(indices)

    def _any_order_match(self, gt: List[GTStep], pred: List[TrajectoryNode]) -> Tuple[int, List[int]]:
        mp, mg = [], set()
        for gi, gs in enumerate(gt):
            for pi, pn in enumerate(pred):
                if pi in mp: continue
                if self.match_node(pn, gs):
                    mp.append(pi); mg.add(gi); break
        return len(mg), mp

    def _exact_match(self, gt: List[GTStep], pred: List[TrajectoryNode]) -> bool:
        return len(gt) == len(pred) and all(self.match_node(p, g) for g, p in zip(gt, pred))

    def _single_tool_use(self, pred: List[TrajectoryNode], focused: List[str]) -> float:
        if not focused: return 1.0
        pn = {n.name.lower() for n in pred}
        return sum(1 for f in focused if any(f.lower() in x for x in pn)) / len(focused)

    def _react_discipline(self, pred: List[TrajectoryNode]) -> float:
        """计算 L→T→L 规范度：每个 Tool 前后是否有 LLM 思考/处理"""
        tools = [i for i, n in enumerate(pred) if n.type == 'TOOL']
        if not tools: return 1.0
        score = 0
        for ti in tools:
            before = ti > 0 and pred[ti-1].type == 'LLM'
            after = ti < len(pred)-1 and pred[ti+1].type == 'LLM'
            if before and after: score += 1.0
            elif before or after: score += 0.5
        return score / len(tools)

    def score(self, gt_steps: List[GTStep], pred_nodes: List[TrajectoryNode],
              focused_tools: Optional[List[str]] = None) -> SixMetricsResult:
        """V1/V2 模式：六项指标"""
        if focused_tools is None: focused_tools = []
        n_gt, n_pred = len(gt_steps), len(pred_nodes)

        exact = self._exact_match(gt_steps, pred_nodes)
        lcs_idx = self._lcs(gt_steps, pred_nodes)
        in_order_cov = len(lcs_idx) / n_gt if n_gt > 0 else 0.0
        any_cnt, any_idx = self._any_order_match(gt_steps, pred_nodes)
        any_order_cov = any_cnt / n_gt if n_gt > 0 else 0.0
        tp = any_cnt; fp = n_pred - tp; fn = n_gt - tp
        prec = tp / n_pred if n_pred > 0 else 0.0
        rec = tp / n_gt if n_gt > 0 else 0.0
        st = self._single_tool_use(pred_nodes, focused_tools)
        rd = self._react_discipline(pred_nodes)

        exact_s = 100.0 if exact else 0.0
        in_order_s = in_order_cov * 100.0
        any_order_s = any_order_cov * 100.0
        prec_s = prec * 100.0; rec_s = rec * 100.0; st_s = st * 100.0

        traj = (self.weights['in_order']*in_order_s + self.weights['precision']*prec_s +
                self.weights['recall']*rec_s + self.weights['any_order']*any_order_s +
                self.weights['exact']*exact_s + self.weights['single_tool']*st_s)

        return SixMetricsResult(
            exact_match=exact, in_order_coverage=in_order_cov, any_order_coverage=any_order_cov,
            precision=prec, recall=rec, single_tool_use=st,
            exact_score=exact_s, in_order_score=in_order_s, any_order_score=any_order_s,
            precision_score=prec_s, recall_score=rec_s, single_tool_score=st_s,
            trajectory_score=traj, react_discipline=rd*100, tp=tp, fp=fp, fn=fn)

    def score_v3(self, gt_steps: List[GTStep], pred_nodes: List[TrajectoryNode],
                 focused_tools: Optional[List[str]] = None) -> SixMetricsResult:
        """V3 宽松模式：AT 匹配 + LLM 规范度作为 bonus/penalty"""
        if focused_tools is None: focused_tools = []
        # Extract AT-only nodes for matching
        at_nodes = [n for n in pred_nodes if n.type in ('AGENT', 'TOOL')]
        # Filter GT to AT-only
        at_gt = [g for g in gt_steps if g.type in ('AGENT', 'TOOL')]
        if not at_gt:
            return self.score(gt_steps, pred_nodes, focused_tools)

        n_gt, n_pred = len(at_gt), len(at_nodes)
        exact = len(gt_steps) == len(pred_nodes) and self._exact_match(gt_steps, pred_nodes)  # V1 exact on full
        lcs_idx = self._lcs(at_gt, at_nodes)
        in_order_cov = len(lcs_idx) / n_gt if n_gt > 0 else 0.0
        any_cnt, any_idx = self._any_order_match(at_gt, at_nodes)
        any_order_cov = any_cnt / n_gt if n_gt > 0 else 0.0
        tp = any_cnt; fp = n_pred - tp; fn = n_gt - tp
        prec = tp / n_pred if n_pred > 0 else 0.0
        rec = tp / n_gt if n_gt > 0 else 0.0
        st = self._single_tool_use(pred_nodes, focused_tools)
        rd = self._react_discipline(pred_nodes)

        exact_s = 100.0 if exact else 0.0
        in_order_s = in_order_cov * 100.0
        any_order_s = any_order_cov * 100.0
        prec_s = prec * 100.0; rec_s = rec * 100.0; st_s = st * 100.0

        # V3: base trajectory score from AT matching, with react_discipline bonus
        base = (self.weights['in_order']*in_order_s + self.weights['precision']*prec_s +
                self.weights['recall']*rec_s + self.weights['any_order']*any_order_s +
                self.weights['exact']*exact_s + self.weights['single_tool']*st_s)
        # React discipline bonus: ±10% of base
        rd_bonus = (rd - 0.7) * 20  # centered at 0.7, range ±6
        traj = min(100, max(0, base + rd_bonus))

        return SixMetricsResult(
            exact_match=exact, in_order_coverage=in_order_cov, any_order_coverage=any_order_cov,
            precision=prec, recall=rec, single_tool_use=st,
            exact_score=exact_s, in_order_score=in_order_s, any_order_score=any_order_s,
            precision_score=prec_s, recall_score=rec_s, single_tool_score=st_s,
            trajectory_score=traj, react_discipline=rd*100, tp=tp, fp=fp, fn=fn)


def load_gt_steps(config: Dict) -> List[GTStep]:
    steps = []
    for s in config.get('ground_truth', {}).get('steps', []):
        steps.append(GTStep(type=s['type'], name_pattern=s.get('name_pattern',''),
                            parent_pattern=s.get('parent_pattern')))
    return steps


def load_focused_tools(config: Dict) -> List[str]:
    return [t['name'] for t in config.get('focused_tools', [])]


def score_trace_light(trace_path: Path) -> Dict:
    try:
        nodes = extract_nodes(trace_path, skip_llm=False)
        agents = sum(1 for n in nodes if n.type == 'AGENT')
        tools = sum(1 for n in nodes if n.type == 'TOOL')
        llms = sum(1 for n in nodes if n.type == 'LLM')
        return {'n_nodes': len(nodes), 'n_agents': agents, 'n_tools': tools, 'n_llms': llms,
                'has_tools': tools > 0, 'tool_variety': len(set(n.name for n in nodes if n.type == 'TOOL'))}
    except:
        return {'n_nodes': 0, 'n_agents': 0, 'n_tools': 0, 'n_llms': 0, 'has_tools': False, 'tool_variety': 0}
