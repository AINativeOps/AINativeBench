"""
HTML Quality Checkers - Additional scoring dimensions for better differentiation
=================================================================================

Provides advanced HTML quality checks to increase scoring variance:
1. Semantic HTML quality (beyond basic tag counting)
2. Marketing effectiveness (CTA quality, value propositions)
3. Responsive design depth (breakpoint usage)
4. SEO optimization depth (beyond meta tags)
5. Accessibility completeness (ARIA, contrast, structure)
"""

import re
from typing import Dict, Tuple, List
from bs4 import BeautifulSoup


def check_semantic_html_quality(html_content: str, soup: BeautifulSoup) -> Tuple[float, Dict]:
    """
    Check semantic HTML quality (15 points max)
    
    Breakdown:
    - Proper heading hierarchy: 4 pts
    - Semantic structure tags: 6 pts  
    - List usage (vs div stacking): 3 pts
    - Landmark roles: 2 pts
    """
    score = 0
    breakdown = {}
    
    # 1. Heading hierarchy (4 pts)
    headings = []
    for level in range(1, 7):
        found = soup.find_all(f'h{level}')
        for h in found:
            headings.append((level, h.get_text().strip()))
    
    hierarchy_score = 0
    if headings:
        # Check if h1 appears first
        if headings[0][0] == 1:
            hierarchy_score += 1.5
        
        # Check for logical progression (no skipping levels)
        prev_level = 0
        no_skip = True
        for level, text in headings:
            if level - prev_level > 1:
                no_skip = False
                break
            prev_level = level
        
        if no_skip:
            hierarchy_score += 1.5
        
        # Check h1 uniqueness
        h1_count = len([h for h in headings if h[0] == 1])
        if h1_count == 1:
            hierarchy_score += 1.0
        elif h1_count == 0:
            hierarchy_score -= 0.5
    
    score += hierarchy_score
    breakdown['heading_hierarchy'] = round(hierarchy_score, 2)
    
    # 2. Semantic structure tags (6 pts)
    semantic_tags = {
        'header': 1.5,
        'nav': 0.5,
        'main': 1.5,
        'article': 1.0,
        'section': 1.0,
        'aside': 0.5,
        'footer': 1.0,
    }
    
    semantic_score = 0
    for tag, points in semantic_tags.items():
        if soup.find(tag):
            semantic_score += points
    
    score += min(semantic_score, 6.0)
    breakdown['semantic_structure'] = round(min(semantic_score, 6.0), 2)
    
    # 3. List usage vs div stacking (3 pts)
    lists = soup.find_all(['ul', 'ol'])
    list_score = 0
    
    if len(lists) >= 3:
        list_score = 3.0
    elif len(lists) == 2:
        list_score = 2.0
    elif len(lists) == 1:
        list_score = 1.0
    
    # Penalty for excessive divs (indicator of poor structure)
    divs = soup.find_all('div')
    if len(divs) > 50 and len(lists) == 0:
        list_score = 0  # Clear div-soup pattern
    
    score += list_score
    breakdown['list_usage'] = list_score
    
    # 4. ARIA landmark roles (2 pts)
    landmarks = soup.find_all(attrs={'role': True})
    landmark_score = min(len(landmarks) * 0.5, 2.0)
    
    score += landmark_score
    breakdown['landmark_roles'] = round(landmark_score, 2)
    
    return round(score, 2), breakdown


def check_marketing_quality(html_content: str, soup: BeautifulSoup) -> Tuple[float, Dict]:
    """
    Check marketing quality (10 points max)
    
    Breakdown:
    - CTA button quality: 4 pts
    - Value propositions: 3 pts
    - Social proof elements: 2 pts
    - Urgency/scarcity indicators: 1 pt
    """
    score = 0
    breakdown = {}
    
    # 1. CTA button quality (4 pts)
    buttons = soup.find_all(['a', 'button'], 
                            class_=re.compile(r'(btn|button|cta|px-|py-)', re.I))
    
    cta_score = 0
    if buttons:
        # Check CTA text quality
        cta_texts = [btn.get_text().strip().lower() for btn in buttons]
        
        # Strong action words
        strong_ctas = ['buy now', 'get started', 'start free trial', 'try free', 
                      'sign up', 'learn more', 'shop now', 'download', 'subscribe',
                      'order now', 'join now', 'claim', 'discover']
        weak_ctas = ['click here', 'submit', 'ok', 'continue', 'next']
        
        strong_count = sum(1 for text in cta_texts 
                          if any(strong in text for strong in strong_ctas))
        weak_count = sum(1 for text in cta_texts 
                        if any(weak in text for weak in weak_ctas))
        
        if strong_count >= 2:
            cta_score = 4.0
        elif strong_count == 1:
            cta_score = 3.0
        elif weak_count > 0:
            cta_score = 1.0
        
        # Bonus for multiple CTAs (conversion optimization)
        if len(buttons) >= 3:
            cta_score = min(cta_score + 0.5, 4.0)
    
    score += cta_score
    breakdown['cta_quality'] = cta_score
    
    # 2. Value propositions (3 pts)
    value_score = 0
    
    # Look for benefit-oriented headings
    headings = soup.find_all(['h1', 'h2', 'h3'])
    heading_texts = [h.get_text().lower() for h in headings]
    
    value_keywords = ['why', 'benefits', 'features', 'advantages', 'best', 
                     'premium', 'professional', 'powerful', 'simple', 'easy']
    
    value_count = sum(1 for text in heading_texts 
                     if any(kw in text for kw in value_keywords))
    
    if value_count >= 3:
        value_score = 3.0
    elif value_count == 2:
        value_score = 2.0
    elif value_count == 1:
        value_score = 1.0
    
    score += value_score
    breakdown['value_propositions'] = value_score
    
    # 3. Social proof (2 pts)
    social_proof_score = 0
    social_keywords = ['review', 'rating', 'customer', 'testimonial', 
                      'trusted', 'star', '★', 'users', 'clients']
    
    if any(kw in html_content.lower() for kw in social_keywords):
        social_proof_score = 2.0
    
    score += social_proof_score
    breakdown['social_proof'] = social_proof_score
    
    # 4. Urgency/scarcity (1 pt)
    urgency_score = 0
    urgency_keywords = ['limited', 'now', 'today', 'offer', 'sale', 
                       'discount', 'save', '%', 'deal']
    
    if any(kw in html_content.lower() for kw in urgency_keywords):
        urgency_score = 1.0
    
    score += urgency_score
    breakdown['urgency_indicators'] = urgency_score
    
    return round(score, 2), breakdown


def check_responsive_quality(html_content: str, soup: BeautifulSoup) -> Tuple[float, Dict]:
    """
    Check responsive design quality (10 points max)
    
    Breakdown:
    - Viewport meta: 2 pts (required)
    - Responsive class usage: 4 pts
    - Mobile-first approach: 2 pts
    - Grid/Flex responsiveness: 2 pts
    """
    score = 0
    breakdown = {}
    
    # 1. Viewport meta (2 pts)
    viewport = soup.find('meta', attrs={'name': 'viewport'})
    viewport_score = 2.0 if viewport else 0
    
    score += viewport_score
    breakdown['viewport'] = viewport_score
    
    # 2. Responsive class usage (4 pts)
    responsive_prefixes = ['sm:', 'md:', 'lg:', 'xl:', '2xl:']
    responsive_counts = {prefix: html_content.count(prefix) 
                        for prefix in responsive_prefixes}
    total_responsive = sum(responsive_counts.values())
    
    if total_responsive >= 30:
        responsive_score = 4.0
    elif total_responsive >= 20:
        responsive_score = 3.5
    elif total_responsive >= 15:
        responsive_score = 3.0
    elif total_responsive >= 10:
        responsive_score = 2.5
    elif total_responsive >= 5:
        responsive_score = 2.0
    elif total_responsive >= 1:
        responsive_score = 1.0
    else:
        responsive_score = 0
    
    score += responsive_score
    breakdown['responsive_classes'] = responsive_score
    
    # 3. Mobile-first approach (2 pts)
    mobile_first_score = 0
    
    # Check if base classes are used before breakpoint modifiers
    # Pattern: "grid-cols-1 lg:grid-cols-2" (mobile-first)
    mobile_first_patterns = [
        r'grid-cols-1.*?(md|lg):grid-cols-[2-9]',
        r'flex-col.*?(md|lg):flex-row',
        r'text-sm.*?(md|lg):text-',
        r'px-4.*?(md|lg):px-',
    ]
    
    mobile_first_count = sum(1 for pattern in mobile_first_patterns 
                            if re.search(pattern, html_content))
    
    if mobile_first_count >= 3:
        mobile_first_score = 2.0
    elif mobile_first_count >= 2:
        mobile_first_score = 1.5
    elif mobile_first_count >= 1:
        mobile_first_score = 1.0
    
    score += mobile_first_score
    breakdown['mobile_first'] = mobile_first_score
    
    # 4. Grid/Flex responsiveness (2 pts)
    grid_flex_score = 0
    
    # Check for responsive grid/flex usage
    if re.search(r'grid.*?(md|lg):grid', html_content):
        grid_flex_score += 1.0
    if re.search(r'flex.*?(md|lg):flex', html_content):
        grid_flex_score += 1.0
    
    score += grid_flex_score
    breakdown['grid_flex_responsive'] = grid_flex_score
    
    return round(score, 2), breakdown


def check_seo_quality(html_content: str, soup: BeautifulSoup) -> Tuple[float, Dict]:
    """
    Check SEO quality (10 points max)
    
    Breakdown:
    - Title tag optimization: 3 pts
    - Meta description: 2 pts
    - Heading structure: 2 pts
    - Content keywords: 2 pts
    - Image optimization: 1 pt
    """
    score = 0
    breakdown = {}
    
    # 1. Title tag (3 pts)
    title = soup.find('title')
    title_score = 0
    
    if title:
        title_text = title.get_text().strip()
        title_len = len(title_text)
        
        # Optimal length: 30-60 characters
        if 30 <= title_len <= 60:
            title_score += 2.0
        elif 20 <= title_len < 30 or 60 < title_len <= 70:
            title_score += 1.5
        elif title_len > 0:
            title_score += 0.5
        
        # Check for action/benefit keywords
        power_words = ['best', 'top', 'premium', 'professional', 'ultimate',
                      'complete', 'advanced', 'smart', 'innovative']
        if any(word in title_text.lower() for word in power_words):
            title_score += 1.0
    
    score += title_score
    breakdown['title_optimization'] = round(title_score, 2)
    
    # 2. Meta description (2 pts)
    meta_desc = soup.find('meta', attrs={'name': 'description'})
    meta_score = 2.0 if meta_desc else 0
    
    score += meta_score
    breakdown['meta_description'] = meta_score
    
    # 3. Heading structure (2 pts)
    heading_score = 0
    
    h1_tags = soup.find_all('h1')
    h2_tags = soup.find_all('h2')
    
    # Exactly one H1
    if len(h1_tags) == 1:
        heading_score += 1.0
    
    # Multiple H2s for structure
    if len(h2_tags) >= 2:
        heading_score += 1.0
    elif len(h2_tags) == 1:
        heading_score += 0.5
    
    score += heading_score
    breakdown['heading_structure'] = heading_score
    
    # 4. Keyword presence (2 pts)
    # Extract likely product keywords from title/h1
    keyword_score = 0
    
    if title:
        title_words = set(title.get_text().lower().split())
        # Check if title keywords appear in body
        body_text = soup.get_text().lower()
        
        keyword_mentions = sum(1 for word in title_words 
                              if len(word) > 4 and body_text.count(word) >= 2)
        
        if keyword_mentions >= 3:
            keyword_score = 2.0
        elif keyword_mentions >= 2:
            keyword_score = 1.5
        elif keyword_mentions >= 1:
            keyword_score = 1.0
    
    score += keyword_score
    breakdown['keyword_presence'] = keyword_score
    
    # 5. Image optimization (1 pt)
    images = soup.find_all('img')
    img_score = 0
    
    if images:
        # All images should have alt tags
        images_with_alt = [img for img in images if img.get('alt')]
        alt_ratio = len(images_with_alt) / len(images)
        img_score = alt_ratio * 1.0
    
    score += img_score
    breakdown['image_optimization'] = round(img_score, 2)
    
    return round(score, 2), breakdown


def check_accessibility_quality(html_content: str, soup: BeautifulSoup) -> Tuple[float, Dict]:
    """
    Check accessibility quality (10 points max)
    
    Breakdown:
    - Image alt attributes: 3 pts
    - ARIA labels/roles: 3 pts
    - Semantic structure: 2 pts
    - Color contrast indicators: 2 pts
    """
    score = 0
    breakdown = {}
    
    # 1. Image alt attributes (3 pts)
    images = soup.find_all('img')
    alt_score = 0
    
    if images:
        images_with_alt = [img for img in images if img.get('alt')]
        alt_ratio = len(images_with_alt) / len(images)
        alt_score = alt_ratio * 3.0
    else:
        alt_score = 3.0  # No images = no problem
    
    score += alt_score
    breakdown['image_alt_tags'] = round(alt_score, 2)
    
    # 2. ARIA usage (3 pts)
    aria_score = 0
    
    # Count ARIA attributes
    aria_labels = soup.find_all(attrs={'aria-label': True})
    aria_roles = soup.find_all(attrs={'role': True})
    aria_described = soup.find_all(attrs={'aria-describedby': True})
    
    total_aria = len(aria_labels) + len(aria_roles) + len(aria_described)
    
    if total_aria >= 8:
        aria_score = 3.0
    elif total_aria >= 5:
        aria_score = 2.5
    elif total_aria >= 3:
        aria_score = 2.0
    elif total_aria >= 1:
        aria_score = 1.0
    
    score += aria_score
    breakdown['aria_usage'] = aria_score
    
    # 3. Semantic structure (2 pts)
    semantic_score = 0
    
    # Check for main, nav, header, footer
    key_landmarks = ['main', 'nav', 'header', 'footer']
    found_landmarks = sum(1 for tag in key_landmarks if soup.find(tag))
    
    semantic_score = (found_landmarks / len(key_landmarks)) * 2.0
    
    score += semantic_score
    breakdown['semantic_landmarks'] = round(semantic_score, 2)
    
    # 4. Color contrast (2 pts)
    contrast_score = 0
    
    # Look for good contrast Tailwind classes
    good_text_classes = ['text-gray-900', 'text-gray-800', 'text-black',
                        'text-white', 'text-gray-100']
    good_bg_classes = ['bg-white', 'bg-gray-900', 'bg-gray-800', 'bg-black']
    
    good_text_count = sum(html_content.count(cls) for cls in good_text_classes)
    good_bg_count = sum(html_content.count(cls) for cls in good_bg_classes)
    
    if good_text_count >= 5 and good_bg_count >= 2:
        contrast_score = 2.0
    elif good_text_count >= 3 or good_bg_count >= 1:
        contrast_score = 1.0
    
    score += contrast_score
    breakdown['color_contrast'] = contrast_score
    
    return round(score, 2), breakdown
