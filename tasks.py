# tasks.py
"""
Fixed tasks.py

KEY CHANGE from broken version:
  Tasks no longer ask agents to "call pdf_extractor tool" or "use json_saver".
  Local LLMs cannot reliably execute tool calls — they just describe them.

  Instead:
  - PDF extraction is done BEFORE agents run (in pipeline_executor.py)
  - Extracted text is injected directly into each task's description
  - Agents ONLY do what they're good at: reading text → producing JSON
  - File saving is done AFTER agents finish (in pipeline_executor.py)

  This makes the system 100% reliable regardless of LLM used.
"""

from crewai import Task


def build_task_inspection(agent, extracted_text: str, image_summary: str) -> Task:
    """Task 1: Analyze inspection report text → structured JSON."""
    return Task(
        description=f"""
You are analyzing a building Inspection Report. The text has already been extracted for you.

EXTRACTED INSPECTION REPORT TEXT:
{extracted_text[:12000]}

IMAGES FOUND IN DOCUMENT:
{image_summary}

YOUR JOB:
Read the text above carefully and produce a structured JSON with EXACTLY this format:

{{
  "document_type": "Inspection Report",
  "property_overview": "Brief property description from the report",
  "areas_observed": [
    {{
      "area_name": "e.g. Roof / Basement / Living Room",
      "observations": ["observation 1", "observation 2"],
      "issues_found": ["issue 1", "issue 2"],
      "image_refs": ["IMG_1", "IMG_2"]
    }}
  ],
  "key_issues": ["list of all major issues found"],
  "general_notes": "any additional context",
  "data_gaps": ["anything missing or unclear in this document"]
}}

STRICT RULES:
- Output ONLY the JSON object — no explanation, no markdown fences, no preamble
- Only use facts present in the extracted text above
- Write "Not Available" for missing fields — never guess or invent
- Match image IDs to areas based on the image summary context clues
- Keep language simple and factual
""",
        expected_output=(
            "A valid JSON object containing the structured inspection analysis. "
            "No markdown, no explanation — raw JSON only."
        ),
        agent=agent,
    )


def build_task_thermal(agent, extracted_text: str, image_summary: str) -> Task:
    """Task 2: Analyze thermal report text → structured JSON."""
    return Task(
        description=f"""
You are analyzing a building Thermal Imaging Report. The text has already been extracted for you.

EXTRACTED THERMAL REPORT TEXT:
{extracted_text[:12000]}

IMAGES FOUND IN DOCUMENT:
{image_summary}

YOUR JOB:
Read the text above carefully and produce a structured JSON with EXACTLY this format:

{{
  "document_type": "Thermal Report",
  "property_overview": "Brief property description if mentioned",
  "scan_conditions": "Ambient temperature, delta-T, time of scan if mentioned, else Not Available",
  "areas_observed": [
    {{
      "area_name": "e.g. Roof / East Wall",
      "thermal_findings": ["specific temperature readings and anomalies"],
      "interpretation": "What this thermal pattern indicates (e.g. moisture, air gap)",
      "image_refs": ["IMG_1"]
    }}
  ],
  "key_thermal_issues": ["list of all thermal anomalies found"],
  "general_notes": "any additional context from the thermal report",
  "data_gaps": ["anything missing or unclear"]
}}

STRICT RULES:
- Output ONLY the JSON object — no explanation, no markdown fences, no preamble
- Distinguish between confirmed findings and probable interpretations
- Include actual temperature values where mentioned (e.g. delta-T = 4.2°C)
- Write "Not Available" for missing fields
- Match images to areas based on the image summary context clues
""",
        expected_output=(
            "A valid JSON object containing the structured thermal analysis. "
            "No markdown, no explanation — raw JSON only."
        ),
        agent=agent,
    )


def build_task_merge(agent, inspection_json: str, thermal_json: str) -> Task:
    """Task 3: Merge both JSONs → final DDR JSON."""
    return Task(
        description=f"""
You are the Chief Diagnostician. Merge findings from two structured documents
into one unified DDR (Detailed Diagnostic Report) JSON.

INSPECTION REPORT ANALYSIS:
{inspection_json}

THERMAL REPORT ANALYSIS:
{thermal_json}

YOUR JOB:
Merge both documents and produce a DDR JSON with EXACTLY this format:

{{
  "property_issue_summary": "2-3 sentence overview of ALL problems at the property",
  "area_wise_observations": [
    {{
      "area": "Area name",
      "observations": ["combined, deduplicated observations from both documents"],
      "image_refs": ["image IDs relevant to this area"],
      "thermal_data": "temperature readings from thermal report, or Not Available"
    }}
  ],
  "probable_root_causes": [
    {{
      "issue": "Issue name",
      "cause": "Probable cause explanation",
      "supporting_evidence": "Which document(s) support this and how"
    }}
  ],
  "severity_assessment": [
    {{
      "issue": "Issue name",
      "severity": "High / Medium / Low",
      "reasoning": "Specific evidence-based reasoning for this severity level",
      "area": "Location"
    }}
  ],
  "recommended_actions": [
    {{
      "action": "Specific action to take",
      "priority": "Immediate / Short-term / Long-term",
      "area": "Location",
      "estimated_urgency": "e.g. Within 7 days / Within 3 months"
    }}
  ],
  "additional_notes": ["any extra context not captured above"],
  "missing_or_unclear_info": ["gaps — write Not Available explicitly"],
  "conflicts_found": ["Any case where inspection and thermal disagree — describe both sides"]
}}

STRICT MERGING RULES:
- Output ONLY the JSON object — no explanation, no markdown fences, no preamble
- NEVER invent a fact not present in either source document
- Same area/issue in both docs → merge into ONE entry, no duplicates
- Documents contradict each other → add to conflicts_found, show both sides
- Something only in one doc → include it, it's still valid
- Severity MUST be backed by specific evidence from the documents
- Simple, client-friendly language — no jargon
- Missing info → write "Not Available"
""",
        expected_output=(
            "A valid JSON object containing the complete merged DDR. "
            "No markdown, no explanation — raw JSON only."
        ),
        agent=agent,
    )


def build_task_review(agent, ddr_json: str) -> Task:
    """Task 4: Review and clean the final DDR JSON."""
    return Task(
        description=f"""
You are the Technical Report Author doing a final quality check.

DRAFT DDR JSON TO REVIEW:
{ddr_json}

YOUR JOB:
Review the DDR JSON above for completeness and quality, then return the final
corrected version. Check:

1. All 7 sections present: property_issue_summary, area_wise_observations,
   probable_root_causes, severity_assessment, recommended_actions,
   additional_notes, missing_or_unclear_info
2. No invented facts — only what's in the source data
3. Severity values are exactly "High", "Medium", or "Low"
4. Priority values are exactly "Immediate", "Short-term", or "Long-term"  
5. Language is simple and client-friendly — no excessive jargon
6. conflicts_found section exists (can be empty list [] if no conflicts)
7. Any missing sections → add them with "Not Available" as value

Return the final, corrected DDR JSON.

STRICT RULES:
- Output ONLY the JSON object — no explanation, no markdown fences, no preamble
- If the input JSON is already good, return it as-is
- Do NOT add new findings that weren't in the draft
""",
        expected_output=(
            "The final reviewed and corrected DDR JSON object. "
            "No markdown, no explanation — raw JSON only."
        ),
        agent=agent,
    )
