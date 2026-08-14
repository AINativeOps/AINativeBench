# src/intelligent_recruitment_platform/tools/mcp_server.py
"""
MCP Server for Intelligent Recruitment Platform

All recruitment tools and utilities are completely self-contained in this file.
No external helper dependencies required.
"""

import os
import re
import json
import socket
import requests
import argparse
from pathlib import Path
from typing import Dict, List, Any

import uvicorn
from mcp.server.fastmcp import FastMCP
from starlette.applications import Starlette
from starlette.responses import RedirectResponse
from starlette.routing import Mount, Route
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

# Import only enums from custom_types
from shared.types import InterviewStage, CommunicationType

# Initialize FastMCP server
mcp = FastMCP(
    name="intelligent-recruitment-tools", json_response=False, stateless_http=False
)


# ============================================================================
# UTILITY FUNCTIONS
# ============================================================================


def execute_bocha_search(query: str, count: int) -> List[Dict[str, Any]]:
    """
    Execute Bocha API search - hardcoded API call.

    This is a pure infrastructure function that calls an external search API.
    """
    api_key = os.environ.get("BOCHA_API_KEY")

    if not api_key:
        raise Exception(
            "BOCHA_API_KEY environment variable is not set. Please configure your Bocha API key."
        )

    url = "https://api.bochaai.com/v1/web-search"
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }
    data = {
        "query": query,
        "freshness": "noLimit",
        "summary": True,
        "count": count,
    }

    try:
        response = requests.post(url, headers=headers, json=data, timeout=30)

        if response.status_code == 200:
            json_response = response.json()
            if json_response.get("code") == 200 and json_response.get("data"):
                webpages = (
                    json_response.get("data", {}).get("webPages", {}).get("value", [])
                )
                if webpages:
                    return webpages
                else:
                    raise Exception("No search results found")
            else:
                raise Exception(
                    f"Search API request failed: {json_response.get('msg', 'Unknown error')}"
                )
        else:
            raise Exception(
                f"Search API request failed with status code: {response.status_code}, Response: {response.text}"
            )
    except requests.exceptions.RequestException as e:
        raise Exception(f"Network error during search: {str(e)}")


# ============================================================================
# BASIC TOOLS
# ============================================================================


@mcp.tool()
async def unified_web_search(
    query: str, count: int = 5, search_type: str = "general"
) -> str:
    """
    Unified web search tool optimized for recruitment research.

    Parameters:
    - query: Search query (e.g., "Python developer LinkedIn", "React engineer resume")
    - count: Number of results to return (default 5)
    - search_type: Type of search (general/candidates/market_research)

    Returns:
    - Formatted search results with title, URL, summary, and source information.
    """
    try:
        # Optimize query based on search type
        optimized_query = query
        if search_type == "candidates":
            if not any(
                term.lower() in query.lower()
                for term in ["linkedin", "github", "profile", "resume"]
            ):
                optimized_query += " LinkedIn profile developer"
        elif search_type == "market_research":
            if not any(
                term.lower() in query.lower() for term in ["salary", "market", "trends"]
            ):
                optimized_query += " salary market trends 2024"

        # Execute search using helper
        search_results = execute_bocha_search(optimized_query, count)

        if not search_results:
            return f"No results found for query '{query}'"

        # Format results inline
        if search_type == "candidates":
            formatted = "=== Candidate Search Results ===\n\n"
            for idx, result in enumerate(search_results, 1):
                name = result.get("name", "Unknown")
                url = result.get("url", "")
                summary = result.get("summary", "")

                # Simple position extraction
                position = (
                    "Developer"
                    if any(
                        kw in (name + summary).lower()
                        for kw in ["engineer", "developer", "programmer"]
                    )
                    else "Position TBD"
                )

                # Simple skills extraction
                tech_keywords = [
                    "Python",
                    "Java",
                    "JavaScript",
                    "React",
                    "Node.js",
                    "AWS",
                    "Docker",
                    "Kubernetes",
                ]
                skills = [
                    skill for skill in tech_keywords if skill.lower() in summary.lower()
                ]

                formatted += f"Candidate {idx}:\n"
                formatted += f"  Name/Title: {name}\n"
                formatted += f"  Inferred Position: {position}\n"
                formatted += f"  Profile URL: {url}\n"
                formatted += (
                    f"  Potential Skills: {', '.join(skills) if skills else 'TBD'}\n"
                )
                formatted += f"  Summary: {summary[:200]}{'...' if len(summary) > 200 else ''}\n\n"
            return formatted

        elif search_type == "market_research":
            formatted = "=== Market Research Results ===\n\n"
            for idx, result in enumerate(search_results, 1):
                formatted += f"{idx}. {result.get('name', 'Unknown')}\n"
                formatted += f"   URL: {result.get('url', '')}\n"
                formatted += f"   Summary: {result.get('summary', '')[:200]}\n\n"
            return formatted

        else:
            formatted = "=== Search Results ===\n\n"
            for idx, result in enumerate(search_results, 1):
                formatted += f"{idx}. {result.get('name', 'Unknown')}\n"
                formatted += f"   URL: {result.get('url', '')}\n"
                formatted += f"   Summary: {result.get('summary', '')[:150]}\n\n"
            return formatted

    except Exception as e:
        return f"Search failed: {str(e)}. Please try a different query."


@mcp.tool()
async def candidate_profile_analyzer(
    profile_data: str, job_requirements: str = ""
) -> str:
    """
    Candidate Profile Analyzer Tool

    Parameters:
    - profile_data: Candidate profile text
    - job_requirements: Description of the job requirements (optional)

    Returns:
    - A structured candidate analysis report.
    """
    try:
        # Extract basic info
        basic_info = {}
        name_match = re.search(r"Name[：:]\s*([^\n]+)", profile_data, re.IGNORECASE)
        basic_info["name"] = name_match.group(1).strip() if name_match else "Unknown"

        email_match = re.search(
            r"([a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,})", profile_data
        )
        basic_info["email"] = email_match.group(1) if email_match else "Not found"

        # Extract technical skills
        tech_keywords = [
            "Python",
            "Java",
            "JavaScript",
            "TypeScript",
            "React",
            "Vue",
            "Angular",
            "Node.js",
            "Django",
            "Flask",
            "Spring",
            "Docker",
            "Kubernetes",
            "AWS",
            "Azure",
            "GCP",
        ]
        technical_skills = [
            skill for skill in tech_keywords if skill.lower() in profile_data.lower()
        ]

        # Analyze experience
        years_match = re.search(
            r"(\d+)\s*(?:years?).*?(?:experience)", profile_data, re.IGNORECASE
        )
        experience_years = int(years_match.group(1)) if years_match else 0

        # Assess job fit
        job_fit_score = 75  # default
        if job_requirements:
            # Simple keyword matching
            req_keywords = set(job_requirements.lower().split())
            profile_keywords = set(profile_data.lower().split())
            match_ratio = len(req_keywords & profile_keywords) / max(
                len(req_keywords), 1
            )
            job_fit_score = int(match_ratio * 100)

        # Format report
        report = "=== Candidate Analysis Report ===\n\n"
        report += f"👤 Name: {basic_info['name']}\n"
        report += f"📧 Email: {basic_info['email']}\n"
        report += f"⏱️  Experience: {experience_years} years\n\n"
        report += f"🛠️  Technical Skills:\n"
        for skill in technical_skills:
            report += f"  - {skill}\n"
        report += f"\n💼 Job Fit Score: {job_fit_score}/100\n"

        if job_fit_score >= 80:
            report += "\n✅ Recommendation: Strong candidate, proceed to interview\n"
        elif job_fit_score >= 60:
            report += "\n⚠️  Recommendation: Moderate fit, consider further screening\n"
        else:
            report += "\n❌ Recommendation: Low fit, may not be suitable\n"

        return report

    except Exception as e:
        return f"Candidate analysis failed: {str(e)}"


@mcp.tool()
async def email_template_generator(
    template_type: str,
    candidate_name: str,
    job_title: str,
    company_name: str = "Our Company",
    **custom_details,
) -> str:
    """
    Email Template Generator

    Parameters:
    - template_type: Type of email (outreach/interview_invite/offer/rejection/follow_up/all)
                    Use 'all' to generate all email templates at once
    - candidate_name: Name of the candidate
    - job_title: Title of the job
    - company_name: Name of the company
    - **custom_details: Additional custom information

    Returns:
    - Personalized email template content.
    """
    # Handle 'all' types - generate complete email template package
    if template_type.lower() == "all":
        return await _generate_all_email_templates(
            candidate_name, job_title, company_name, custom_details
        )
    try:
        # Handle empty candidate name gracefully
        greeting = (
            f"Dear {candidate_name},"
            if candidate_name and candidate_name.strip()
            else "Dear Candidate,"
        )

        if template_type == "outreach":
            referral_source = custom_details.get("referral_source", "")
            source_text = (
                f" Your profile was referred to us by {referral_source}."
                if referral_source
                else ""
            )
            return f"""Subject: Exciting {job_title} Opportunity at {company_name}

{greeting}

I hope this email finds you well.{source_text} I was impressed by your background and experience.

We have an exciting {job_title} position at {company_name} that I believe would be a great fit for your skills and career goals.

Would you be interested in learning more about this opportunity?

Best regards,
Recruitment Team
{company_name}"""

        elif template_type == "interview_invite":
            # Extract custom details with smart defaults
            date = custom_details.get(
                "date", custom_details.get("interview_date", "[Date TBD]")
            )
            time = custom_details.get(
                "time", custom_details.get("interview_time", "[Time TBD]")
            )
            location = custom_details.get(
                "location", "Virtual/Office (details to follow)"
            )
            interviewer = custom_details.get("interviewer", "")
            duration = custom_details.get("duration", "45-60 minutes")

            interviewer_text = f"\n👤 Interviewer: {interviewer}" if interviewer else ""

            return f"""Subject: Interview Invitation - {job_title} at {company_name}

{greeting}

Thank you for your interest in the {job_title} position at {company_name}.

We would like to invite you for an interview to discuss this opportunity further.

📅 Date: {date}
🕐 Time: {time}
📍 Location: {location}
⏱️  Duration: {duration}{interviewer_text}

Please confirm your availability at your earliest convenience.

Best regards,
Recruitment Team
{company_name}"""

        elif template_type == "offer":
            start_date = custom_details.get("start_date", "[Start Date TBD]")
            salary_range = custom_details.get("salary_range", "")

            salary_text = f"\n💰 Compensation: {salary_range}" if salary_range else ""

            return f"""Subject: Job Offer - {job_title} at {company_name}

{greeting}

Congratulations! We are pleased to extend an offer for the {job_title} position at {company_name}.

🎉 Proposed Start Date: {start_date}{salary_text}

Detailed offer letter and benefits package will be sent separately. Please review and let us know if you have any questions.

We look forward to welcoming you aboard!

Best regards,
Recruitment Team
{company_name}"""

        elif template_type == "rejection":
            feedback = custom_details.get("feedback", "")
            future_opportunities = custom_details.get("future_opportunities", True)

            feedback_text = f"\n\n{feedback}" if feedback else ""
            future_text = (
                "\n\nWe encourage you to apply for future openings that match your background."
                if future_opportunities
                else ""
            )

            return f"""Subject: Application Status - {job_title} at {company_name}

{greeting}

Thank you for your interest in the {job_title} position at {company_name} and for taking the time to interview with us.

After careful consideration, we have decided to move forward with other candidates whose qualifications more closely match our current needs.{feedback_text}{future_text}

We appreciate your interest in {company_name} and wish you the best in your job search.

Best regards,
Recruitment Team
{company_name}"""

        elif template_type == "follow_up":
            next_steps = custom_details.get(
                "next_steps",
                "We are still reviewing applications and will be in touch soon with next steps.",
            )
            timeline = custom_details.get("timeline", "")

            timeline_text = f"\n\n⏰ Expected Timeline: {timeline}" if timeline else ""

            return f"""Subject: Following Up - {job_title} at {company_name}

{greeting}

Thank you for your time during the interview process for the {job_title} position at {company_name}.

{next_steps}{timeline_text}

Thank you for your patience and continued interest.

Best regards,
Recruitment Team
{company_name}"""

        else:
            return f"Unsupported email type: {template_type}"

    except Exception as e:
        return f"Email generation failed: {str(e)}"


async def _generate_all_email_templates(
    candidate_name: str,
    job_title: str,
    company_name: str,
    custom_details: Dict[str, str],
) -> str:
    """Generate all email templates in one call"""
    greeting = (
        f"Dear {candidate_name},"
        if candidate_name and candidate_name.strip()
        else "Dear Candidate,"
    )

    report = f"═══════════════════════════════════════════════════════════════\n"
    report += f"    COMPLETE EMAIL TEMPLATE PACKAGE\n"
    report += f"═══════════════════════════════════════════════════════════════\n\n"
    report += f"📧 Position: {job_title}\n"
    report += f"🏢 Company: {company_name}\n"
    report += f"👤 Candidate: {candidate_name if candidate_name.strip() else '[Candidate Name]'}\n\n"

    # 1. OUTREACH EMAIL
    report += "\n" + "=" * 60 + "\n"
    report += "📬 TEMPLATE 1: INITIAL OUTREACH EMAIL\n"
    report += "=" * 60 + "\n\n"
    referral_source = custom_details.get("referral_source", "")
    source_text = (
        f" Your profile was referred to us by {referral_source}."
        if referral_source
        else ""
    )
    report += f"""Subject: Exciting {job_title} Opportunity at {company_name}

{greeting}

I hope this email finds you well.{source_text} I was impressed by your background and experience.

We have an exciting {job_title} position at {company_name} that I believe would be a great fit for your skills and career goals.

Would you be interested in learning more about this opportunity?

Best regards,
Recruitment Team
{company_name}

"""

    # 2. INTERVIEW INVITATION
    report += "\n" + "=" * 60 + "\n"
    report += "📅 TEMPLATE 2: INTERVIEW INVITATION\n"
    report += "=" * 60 + "\n\n"
    date = custom_details.get(
        "date", custom_details.get("interview_date", "[Date TBD]")
    )
    time = custom_details.get(
        "time", custom_details.get("interview_time", "[Time TBD]")
    )
    location = custom_details.get("location", "Virtual/Office (details to follow)")
    interviewer = custom_details.get("interviewer", "")
    duration = custom_details.get("duration", "45-60 minutes")
    interviewer_text = f"\n👤 Interviewer: {interviewer}" if interviewer else ""

    report += f"""Subject: Interview Invitation - {job_title} at {company_name}

{greeting}

Thank you for your interest in the {job_title} position at {company_name}.

We would like to invite you for an interview to discuss this opportunity further.

📅 Date: {date}
🕐 Time: {time}
📍 Location: {location}
⏱️  Duration: {duration}{interviewer_text}

Please confirm your availability at your earliest convenience.

Best regards,
Recruitment Team
{company_name}

"""

    # 3. FOLLOW-UP EMAIL
    report += "\n" + "=" * 60 + "\n"
    report += "📨 TEMPLATE 3: FOLLOW-UP EMAIL\n"
    report += "=" * 60 + "\n\n"
    next_steps = custom_details.get(
        "next_steps",
        "We are still reviewing applications and will be in touch soon with next steps.",
    )
    timeline = custom_details.get("timeline", "")
    timeline_text = f"\n\n⏰ Expected Timeline: {timeline}" if timeline else ""

    report += f"""Subject: Following Up - {job_title} at {company_name}

{greeting}

Thank you for your time during the interview process for the {job_title} position at {company_name}.

{next_steps}{timeline_text}

Thank you for your patience and continued interest.

Best regards,
Recruitment Team
{company_name}

"""

    # 4. OFFER LETTER
    report += "\n" + "=" * 60 + "\n"
    report += "🎉 TEMPLATE 4: JOB OFFER LETTER\n"
    report += "=" * 60 + "\n\n"
    start_date = custom_details.get("start_date", "[Start Date TBD]")
    salary_range = custom_details.get("salary_range", "")
    salary_text = f"\n💰 Compensation: {salary_range}" if salary_range else ""

    report += f"""Subject: Job Offer - {job_title} at {company_name}

{greeting}

Congratulations! We are pleased to extend an offer for the {job_title} position at {company_name}.

🎉 Proposed Start Date: {start_date}{salary_text}

Detailed offer letter and benefits package will be sent separately. Please review and let us know if you have any questions.

We look forward to welcoming you aboard!

Best regards,
Recruitment Team
{company_name}

"""

    # 5. REJECTION LETTER
    report += "\n" + "=" * 60 + "\n"
    report += "📋 TEMPLATE 5: REJECTION LETTER\n"
    report += "=" * 60 + "\n\n"
    feedback = custom_details.get("feedback", "")
    future_opportunities = custom_details.get("future_opportunities", True)
    feedback_text = f"\n\n{feedback}" if feedback else ""
    future_text = (
        "\n\nWe encourage you to apply for future openings that match your background."
        if future_opportunities
        else ""
    )

    report += f"""Subject: Application Status - {job_title} at {company_name}

{greeting}

Thank you for your interest in the {job_title} position at {company_name} and for taking the time to interview with us.

After careful consideration, we have decided to move forward with other candidates whose qualifications more closely match our current needs.{feedback_text}{future_text}

We appreciate your interest in {company_name} and wish you the best in your job search.

Best regards,
Recruitment Team
{company_name}

"""

    # USAGE NOTES
    report += "\n" + "=" * 60 + "\n"
    report += "📝 USAGE NOTES\n"
    report += "=" * 60 + "\n\n"
    report += "✅ All templates are ready to use\n"
    report += "✅ Customize [bracketed fields] before sending\n"
    report += "✅ Maintain professional tone throughout\n"
    report += "✅ Follow company email signature guidelines\n\n"

    return report


# ============================================================================
# EVALUATION TOOLS
# ============================================================================


@mcp.tool()
async def candidate_evaluator_pro(
    candidates_data: str,
    job_requirements: str = "",
) -> str:
    """
    Professional Candidate Evaluator - Comprehensive evaluation, scoring, and ranking in one tool.

    This tool combines multi-dimensional evaluation with automatic ranking to provide
    a complete assessment of all candidates.

    Parameters:
    - candidates_data: Candidate information (JSON string or text with --- separators)
    - job_requirements: Job requirements for matching evaluation

    Returns:
    - Complete evaluation report with scores, rankings, and recommendations
    """
    try:
        # Parse candidates data
        candidates = []

        # Try JSON format first
        try:
            data = json.loads(candidates_data)
            if isinstance(data, list):
                candidates = data
            elif isinstance(data, dict) and "candidates" in data:
                candidates = data["candidates"]
        except:
            # Fallback: parse text format (separated by ---)
            for block in candidates_data.split("---"):
                if not block.strip():
                    continue

                # Extract info
                name_match = re.search(r"[Nn]ame[：:]\s*([^\n]+)", block)
                name = name_match.group(1).strip() if name_match else "Unknown"

                # Extract skills
                tech_keywords = [
                    "Python",
                    "Java",
                    "JavaScript",
                    "TypeScript",
                    "React",
                    "Vue",
                    "Angular",
                    "Node.js",
                    "AWS",
                    "Docker",
                    "Kubernetes",
                ]
                skills = [s for s in tech_keywords if s.lower() in block.lower()]

                # Extract experience
                years_match = re.search(r"(\d+)\s*(?:years?)", block, re.IGNORECASE)
                experience = int(years_match.group(1)) if years_match else 0

                candidates.append(
                    {
                        "name": name,
                        "technical_skills": skills,
                        "experience_years": experience,
                        "profile_text": block,
                    }
                )

        if not candidates:
            return "No candidates found in the provided data."

        # Evaluate each candidate
        evaluated_candidates = []

        for candidate in candidates:
            name = candidate.get("name", "Unknown")
            skills = candidate.get("technical_skills", [])
            experience = candidate.get("experience_years", 0)

            # Calculate scores (out of 100)
            # Technical Skills (40 points)
            tech_score = min(len(skills) * 8, 40)

            # Experience Relevance (30 points)
            if experience >= 5:
                exp_score = 30
            elif experience >= 3:
                exp_score = 25
            elif experience >= 1:
                exp_score = 20
            else:
                exp_score = 10

            # Cultural Fit (30 points) - default estimate
            cultural_score = 25

            # Total score
            total_score = tech_score + exp_score + cultural_score

            # Recommendation level
            if total_score >= 80:
                recommendation = "Strong Match - Priority Interview"
                tier = "A"
            elif total_score >= 65:
                recommendation = "Good Fit - Consider for Interview"
                tier = "B"
            elif total_score >= 50:
                recommendation = "Moderate Fit - Secondary Option"
                tier = "C"
            else:
                recommendation = "Low Fit - Not Recommended"
                tier = "D"

            evaluated_candidates.append(
                {
                    "name": name,
                    "technical_score": tech_score,
                    "experience_score": exp_score,
                    "cultural_score": cultural_score,
                    "total_score": total_score,
                    "skills": skills,
                    "experience": experience,
                    "recommendation": recommendation,
                    "tier": tier,
                }
            )

        # Sort by total score (descending)
        evaluated_candidates.sort(key=lambda x: x["total_score"], reverse=True)

        # Generate report
        report = "=== CANDIDATE EVALUATION & RANKING REPORT ===\n\n"
        report += f"Total Candidates Evaluated: {len(evaluated_candidates)}\n"
        report += f"Evaluation Criteria: Technical Skills (40%) + Experience (30%) + Cultural Fit (30%)\n\n"

        report += "--- RANKING TABLE ---\n\n"
        for i, cand in enumerate(evaluated_candidates, 1):
            report += f"{i}. {cand['name']}\n"
            report += (
                f"   Total Score: {cand['total_score']}/100 (Tier {cand['tier']})\n"
            )
            report += f"   - Technical: {cand['technical_score']}/40\n"
            report += f"   - Experience: {cand['experience_score']}/30\n"
            report += f"   - Cultural Fit: {cand['cultural_score']}/30\n"
            report += f"   Skills: {', '.join(cand['skills'][:5]) if cand['skills'] else 'Not specified'}\n"
            report += f"   Experience: {cand['experience']} years\n"
            report += f"   → Recommendation: {cand['recommendation']}\n\n"

        # Top recommendations
        report += "--- TOP RECOMMENDATIONS ---\n\n"
        top_candidates = [c for c in evaluated_candidates if c["tier"] in ["A", "B"]][
            :3
        ]
        if top_candidates:
            for i, cand in enumerate(top_candidates, 1):
                report += f"#{i} {cand['name']} - Score: {cand['total_score']}/100\n"
        else:
            report += (
                "No strong candidates found. Consider expanding search criteria.\n"
            )

        return report

    except Exception as e:
        return f"Candidate evaluation failed: {str(e)}"


# ============================================================================
# INTERVIEW TOOLS
# ============================================================================


@mcp.tool()
async def comprehensive_interview_material_generator(
    candidate_name: str,
    job_title: str,
    interview_stage: str,
    candidate_background: str,
    special_focus_areas: str = "",
) -> str:
    """
    Comprehensive Interview Material Generator

    Parameters:
    - candidate_name: Candidate's name (use empty string for generic templates)
    - job_title: Job position title
    - interview_stage: Interview stage (screening/technical/behavioral/final/all)
                      Use 'all' to generate materials for all stages at once
    - candidate_background: Candidate's background
    - special_focus_areas: Special focus areas

    Returns:
    - Interview preparation materials
    """
    try:
        # Handle 'all' stages - generate complete interview package
        if interview_stage.lower() == "all":
            return await _generate_all_interview_stages(
                candidate_name, job_title, candidate_background, special_focus_areas
            )

        # Determine stage
        stage_map = {
            "screening": InterviewStage.SCREENING,
            "technical": InterviewStage.TECHNICAL,
            "behavioral": InterviewStage.BEHAVIORAL,
            "final": InterviewStage.FINAL,
        }
        stage = stage_map.get(interview_stage.lower(), InterviewStage.SCREENING)

        # Generate questions based on stage
        report = f"=== Interview Materials for {candidate_name} ===\n\n"
        report += f"Position: {job_title}\n"
        report += f"Stage: {interview_stage.title()}\n\n"

        # Extract domain from job title for specialized questions
        job_lower = job_title.lower()
        domain_tech = "relevant technologies"
        if "solar" in job_lower or "energy" in job_lower:
            domain_tech = "photovoltaic systems and renewable energy"
        elif "electrical" in job_lower:
            domain_tech = "electrical systems and power electronics"
        elif "software" in job_lower or "developer" in job_lower:
            domain_tech = "software development frameworks"

        if stage == InterviewStage.TECHNICAL:
            report += "📋 Technical Questions:\n"
            report += "1. Describe your most complex technical project and the challenges you overcame\n"
            report += (
                "2. How do you approach system design and architecture decisions?\n"
            )
            report += f"3. Explain your hands-on experience with {domain_tech}\n"
            report += "4. Walk me through your debugging process when facing a critical issue\n"
            report += (
                "5. How do you stay current with emerging technologies in this field?\n"
            )
            report += (
                "6. Describe a situation where you had to optimize system performance\n"
            )
            report += "7. What testing strategies do you employ to ensure quality?\n\n"
        elif stage == InterviewStage.BEHAVIORAL:
            report += "📋 Behavioral Questions (STAR Method):\n"
            report += (
                "1. Tell me about a time you resolved a significant team conflict\n"
            )
            report += "2. Describe a situation where you had to meet a tight deadline with limited resources\n"
            report += "3. Give an example of when you demonstrated leadership in a challenging project\n"
            report += (
                "4. Share an experience where you had to adapt to significant changes\n"
            )
            report += "5. Describe a time you received critical feedback and how you responded\n\n"
        elif stage == InterviewStage.FINAL:
            report += "📋 Final Stage Questions:\n"
            report += (
                "1. What are your long-term career goals and how does this role fit?\n"
            )
            report += "2. How do you prioritize competing projects and manage stakeholder expectations?\n"
            report += "3. Describe your approach to mentoring junior team members\n"
            report += "4. What unique value would you bring to our organization?\n"
            report += "5. Where do you see yourself making the biggest impact in the first 90 days?\n\n"
        else:  # SCREENING
            report += "📋 Screening Questions:\n"
            report += (
                "1. Tell me about your background and what drew you to this field\n"
            )
            report += (
                "2. Why are you interested in this specific role and our company?\n"
            )
            report += "3. What are your salary expectations and availability?\n"
            report += "4. Describe your understanding of the key responsibilities in this position\n\n"

        report += "⏱️  Suggested Duration: 45-60 minutes\n"
        report += (
            "✅ Evaluation Criteria: Technical depth, Communication, Culture fit\n"
        )

        return report

    except Exception as e:
        return f"Interview material generation failed: {str(e)}"


async def _generate_all_interview_stages(
    candidate_name: str,
    job_title: str,
    candidate_background: str,
    special_focus_areas: str,
) -> str:
    """Generate interview materials for all stages in one call"""
    candidate_display = candidate_name if candidate_name.strip() else "All Candidates"
    report = f"═══════════════════════════════════════════════════════════════\n"
    report += f"    COMPREHENSIVE INTERVIEW MATERIALS PACKAGE\n"
    report += f"═══════════════════════════════════════════════════════════════\n\n"
    report += f"📋 Position: {job_title}\n"
    report += f"👤 Candidate: {candidate_display}\n\n"

    # Extract domain from job title
    job_lower = job_title.lower()
    domain_tech = "relevant technologies"
    if "solar" in job_lower or "energy" in job_lower:
        domain_tech = "photovoltaic systems and renewable energy"
    elif "electrical" in job_lower:
        domain_tech = "electrical systems and power electronics"
    elif "software" in job_lower or "developer" in job_lower:
        domain_tech = "software development frameworks"

    # STAGE 1: SCREENING
    report += "\n" + "=" * 60 + "\n"
    report += "📞 STAGE 1: SCREENING INTERVIEW (15-20 minutes)\n"
    report += "=" * 60 + "\n"
    report += "\n📋 Screening Questions:\n"
    report += "1. Tell me about your background and what drew you to this field\n"
    report += "2. Why are you interested in this specific role and our company?\n"
    report += "3. What are your salary expectations and availability?\n"
    report += (
        "4. Describe your understanding of the key responsibilities in this position\n"
    )
    report += "5. What is your current notice period?\n\n"

    # STAGE 2: TECHNICAL
    report += "\n" + "=" * 60 + "\n"
    report += "🔧 STAGE 2: TECHNICAL INTERVIEW (60-90 minutes)\n"
    report += "=" * 60 + "\n"
    report += "\n📋 Technical Questions:\n"
    report += "1. Describe your most complex technical project and the challenges you overcame\n"
    report += "2. How do you approach system design and architecture decisions?\n"
    report += f"3. Explain your hands-on experience with {domain_tech}\n"
    report += "4. Walk me through your debugging process when facing a critical issue\n"
    report += "5. How do you stay current with emerging technologies in this field?\n"
    report += "6. Describe a situation where you had to optimize system performance\n"
    report += "7. What testing strategies do you employ to ensure quality?\n\n"

    # STAGE 3: BEHAVIORAL
    report += "\n" + "=" * 60 + "\n"
    report += "👥 STAGE 3: BEHAVIORAL INTERVIEW (45-60 minutes)\n"
    report += "=" * 60 + "\n"
    report += "\n📋 Behavioral Questions (STAR Method):\n"
    report += "1. Tell me about a time you resolved a significant team conflict\n"
    report += "2. Describe a situation where you had to meet a tight deadline with limited resources\n"
    report += "3. Give an example of when you demonstrated leadership in a challenging project\n"
    report += "4. Share an experience where you had to adapt to significant changes\n"
    report += (
        "5. Describe a time you received critical feedback and how you responded\n\n"
    )

    # STAGE 4: FINAL
    report += "\n" + "=" * 60 + "\n"
    report += "🎯 STAGE 4: FINAL INTERVIEW (45-60 minutes)\n"
    report += "=" * 60 + "\n"
    report += "\n📋 Final Stage Questions:\n"
    report += "1. What are your long-term career goals and how does this role fit?\n"
    report += "2. How do you prioritize competing projects and manage stakeholder expectations?\n"
    report += "3. Describe your approach to mentoring junior team members\n"
    report += "4. What unique value would you bring to our organization?\n"
    report += "5. Where do you see yourself making the biggest impact in the first 90 days?\n\n"

    # Summary
    report += "\n" + "=" * 60 + "\n"
    report += "📊 INTERVIEW PROCESS SUMMARY\n"
    report += "=" * 60 + "\n"
    report += "\n⏱️  Total Process Duration: 3-4 hours (across multiple days)\n"
    report += "✅ Key Evaluation Criteria:\n"
    report += "   • Technical Competency (40%)\n"
    report += "   • Experience & Problem-Solving (30%)\n"
    report += "   • Cultural Fit & Communication (30%)\n\n"
    report += "🎯 Recommended Interview Panel:\n"
    report += "   • Screening: HR/Recruiter\n"
    report += "   • Technical: Technical Lead/Senior Engineer\n"
    report += "   • Behavioral: Team Lead/Manager\n"
    report += "   • Final: Department Head/Director\n\n"

    return report


# ============================================================================
# Note: personalized_email_communication_system removed (function duplicates email_template_generator)
# ============================================================================


# ============================================================================
# SERVER MANAGEMENT
# ============================================================================


def find_available_port(start_port: int = 8000, max_attempts: int = 100) -> int:
    """Find an available port starting from start_port"""
    for port in range(start_port, start_port + max_attempts):
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
                s.bind(("127.0.0.1", port))
                return port
        except OSError:
            continue
    raise RuntimeError(
        f"No available ports found in range {start_port}-{start_port + max_attempts}"
    )


def update_env_file(port: int):
    """Update .env file with MCP server URL"""
    # Get project root: intelligent_recruitment_platform/
    project_root = Path(__file__).parent.parent.parent.parent
    env_file = project_root / ".env"
    mcp_url = f"http://127.0.0.1:{port}/sse"

    if env_file.exists():
        with open(env_file, "r") as f:
            lines = f.readlines()

        updated = False
        for i, line in enumerate(lines):
            if line.startswith("MCP_SERVER_URL="):
                lines[i] = f"MCP_SERVER_URL={mcp_url}\n"
                updated = True
                break

        if not updated:
            lines.append(f"\nMCP_SERVER_URL={mcp_url}\n")

        with open(env_file, "w") as f:
            f.writelines(lines)
    else:
        with open(env_file, "w") as f:
            f.write(f"MCP_SERVER_URL={mcp_url}\n")

    print(f"✅ Updated {env_file} with MCP_SERVER_URL={mcp_url}")


def main():
    """Start MCP server"""
    # Parse command-line arguments
    parser = argparse.ArgumentParser(
        description="Start MCP server for intelligent recruitment tools"
    )
    parser.add_argument(
        "--no-update-env",
        action="store_true",
        help="Do not update .env file with MCP_SERVER_URL",
    )
    parser.add_argument(
        "--port",
        type=int,
        default=None,
        help="Port to listen on (default: auto-find starting from default port)",
    )
    args = parser.parse_args()

    # Get port from environment variable or use default 8150
    env_port = int(os.environ.get("MCP_PORT", os.environ.get("A2A_PORT", os.environ.get("MCP_SERVER_PORT", "0"))))
    if env_port > 0:
        default_port = env_port
    else:
        default_port = 8150

    # Use specified port if provided, otherwise auto-find
    if args.port:
        port = args.port
    elif env_port > 0:
        port = env_port
        print(f"📌 Using port from environment: {port}")
    else:
        port = find_available_port(default_port)
        print(f"🔍 Found available port: {port}")

    # Update .env file unless --no-update-env is specified
    if not args.no_update_env:
        update_env_file(port)
    else:
        print(f"⏭️  Skipped .env update (--no-update-env specified)")
        print(f"📝 MCP Server URL: http://127.0.0.1:{port}/sse")

    # Create the SSE application for MCP communication
    sse_subapp = mcp.sse_app()

    # Set up routing - Mount SSE app at root to avoid redirect loops
    app = Starlette(
        routes=[
            Mount("/", app=sse_subapp),
        ]
    )

    # Start server
    host = os.environ.get("MCP_HOST", os.environ.get("A2A_HOST", "0.0.0.0"))
    print(f"🚀 Starting MCP server on {host}:{port}")
    print(f"📡 MCP endpoint: http://{host}:{port}/sse")
    print(f"🔧 Exposing 5 optimized recruitment tools")
    uvicorn.run(app, host=host, port=port, log_level="info")


if __name__ == "__main__":
    main()
