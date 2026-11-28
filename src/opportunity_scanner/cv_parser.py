"""CV / Resume parser supporting PDF, DOCX, TXT, Markdown, and raw text."""

from __future__ import annotations

import re
import shutil
import subprocess
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

from .models import CandidateProfile

# Canonical skills organized by category: canonical -> list of regex patterns
SKILL_TAXONOMY: dict[str, dict[str, list[str]]] = {
    "programming_languages": {
        "Python": [r"\bpython\b"],
        "JavaScript": [r"\bjavascript\b", r"\bjs\b"],
        "TypeScript": [r"\btypescript\b", r"\bts\b"],
        "Java": [r"\bjava\b"],
        "C++": [r"(?<![\w+#])c\+\+(?![\w+#])", r"\bcpp\b"],
        "C": [r"(?<![\w+#/])c(?![\w+#/])(?=\s*[,/;|)]|\s+programming|\s+language)"],
        "C#": [r"(?<![\w+#])c#(?![\w+#])", r"\bcsharp\b"],
        "Go": [r"\bgolang\b", r"\bgo\s+(?:lang|programming|backend|microservices)\b"],
        "Rust": [r"\brust\b"],
        "Swift": [r"\bswift\b"],
        "Kotlin": [r"\bkotlin\b"],
        "SQL": [r"\bsql\b", r"\bpostgresql\b", r"\bmysql\b", r"\bsqlite\b"],
        "R": [r"\br\s+(?:programming|studio|language|stats|statistics)\b", r"\brstudio\b"],
        "MATLAB": [r"\bmatlab\b"],
        "Scala": [r"\bscala\b"],
        "PHP": [r"\bphp\b"],
        "Ruby": [r"\bruby\b"],
        "Bash": [r"\bbash\b", r"\bshell\s+scripting\b"],
        "Solidity": [r"\bsolidity\b"],
        "Julia": [r"\bjulia\b"],
    },
    "web_mobile_frameworks": {
        "React": [r"\breact(?:\.?js)?\b"],
        "Next.js": [r"\bnext\.?js\b"],
        "Vue": [r"\bvue(?:\.?js)?\b"],
        "Angular": [r"\bangular\b"],
        "Node.js": [r"\bnode\.?js\b"],
        "Express": [r"\bexpress(?:\.?js)?\b"],
        "FastAPI": [r"\bfastapi\b"],
        "Django": [r"\bdjango\b"],
        "Flask": [r"\bflask\b"],
        "Spring Boot": [r"\bspring\s*boot\b", r"\bspring\s+framework\b"],
        "GraphQL": [r"\bgraphql\b"],
        "REST API": [r"\brest(?:ful)?\s*apis?\b"],
        "Flutter": [r"\bflutter\b"],
        "React Native": [r"\breact\s+native\b"],
        "HTML/CSS": [r"\bhtml5?\b", r"\bcss3?\b", r"\btailwind(?:\s*css)?\b"],
    },
    "ai_ml_data": {
        "Machine Learning": [r"\bmachine\s+learning\b", r"\bml\b"],
        "Deep Learning": [r"\bdeep\s+learning\b", r"\bneural\s+networks?\b"],
        "PyTorch": [r"\bpytorch\b"],
        "TensorFlow": [r"\btensorflow\b", r"\bkeras\b"],
        "scikit-learn": [r"\bscikit-?learn\b", r"\bsklearn\b"],
        "NLP": [r"\bnlp\b", r"\bnatural\s+language\s+processing\b"],
        "LLMs": [r"\bllms?\b", r"\blarge\s+language\s+models?\b", r"\blangchain\b", r"\brag\b"],
        "Computer Vision": [r"\bcomputer\s+vision\b", r"\bopencv\b", r"\byolo\b"],
        "Pandas": [r"\bpandas\b"],
        "NumPy": [r"\bnumpy\b"],
        "Data Analysis": [r"\bdata\s+analys(?:is|tics)\b", r"\btableau\b", r"\bpower\s*bi\b"],
        "Spark": [r"\b(?:apache\s+)?spark\b", r"\bpyspark\b"],
        "Statistics": [r"\bstatistics\b", r"\bstatistical\s+modeling\b", r"\beconometrics\b"],
    },
    "cloud_devops_security": {
        "Docker": [r"\bdocker\b"],
        "Kubernetes": [r"\bkubernetes\b", r"\bk8s\b"],
        "AWS": [r"\baws\b", r"\bamazon\s+web\s+services\b"],
        "GCP": [r"\bgcp\b", r"\bgoogle\s+cloud\b"],
        "Azure": [r"\bazure\b"],
        "Linux": [r"\blinux\b", r"\bubuntu\b"],
        "Git": [r"\bgit\b", r"\bgithub\b"],
        "CI/CD": [r"\bci/cd\b", r"\bgithub\s+actions\b", r"\bjenkins\b"],
        "Terraform": [r"\bterraform\b"],
        "Cybersecurity": [r"\bcybersecurity\b", r"\bpenetration\s+testing\b", r"\bctf\b", r"\binfosec\b"],
        "Networking": [r"\bcomputer\s+networks?\b", r"\btcp/ip\b", r"\bwireshark\b"],
    },
    "hardware_engineering": {
        "Embedded Systems": [r"\bembedded\s+systems?\b", r"\bmicrocontrollers?\b", r"\bstm32\b", r"\barduino\b", r"\braspberry\s+pi\b"],
        "ROS": [r"\bros2?\b", r"\brobot\s+operating\s+system\b"],
        "Robotics": [r"\brobotics?\b", r"\bautonomous\s+systems?\b"],
        "FPGA/Verilog": [r"\bfpga\b", r"\bverilog\b", r"\bvhdl\b"],
        "CAD/SolidWorks": [r"\bsolidworks\b", r"\bautocad\b", r"\bcad\b", r"\bfusion\s*360\b"],
        "PCB Design": [r"\bpcb\b", r"\bkicad\b", r"\baltium\b"],
        "Control Systems": [r"\bcontrol\s+systems?\b", r"\bsimulink\b"],
    },
    "design_product": {
        "UI/UX Design": [r"\bui/ux\b", r"\bux\s+design\b", r"\buser\s+research\b", r"\bwireframing\b"],
        "Figma": [r"\bfigma\b"],
        "Product Management": [r"\bproduct\s+management\b", r"\broadmapping\b", r"\ba/b\s+testing\b"],
        "Graphic Design": [r"\bphotoshop\b", r"\billustrator\b", r"\bgraphic\s+design\b"],
    },
    "finance_business": {
        "Financial Modeling": [r"\bfinancial\s+modeling\b", r"\bdcf\b", r"\bvaluation\b"],
        "Excel": [r"\bexcel\b", r"\bvba\b"],
        "Quantitative Finance": [r"\bquantitative\b", r"\bquant\b", r"\balgorithmic\s+trading\b"],
        "Consulting": [r"\bconsulting\b", r"\bstrategy\b", r"\bmarket\s+research\b"],
        "Marketing": [r"\bdigital\s+marketing\b", r"\bseo\b", r"\bgrowth\s+marketing\b"],
    },
    "science_policy_impact": {
        "Bioinformatics": [r"\bbioinformatics\b", r"\bgenomics\b", r"\bcomputational\s+biology\b"],
        "Wet Lab": [r"\bpcr\b", r"\bcrispr\b", r"\bcell\s+culture\b", r"\blaboratory\b"],
        "Climate/Sustainability": [r"\bclimate\b", r"\bsustainability\b", r"\brenewable\s+energy\b", r"\besg\b"],
        "Policy & Research": [r"\bpublic\s+policy\b", r"\bpolicy\s+analysis\b", r"\binternational\s+relations\b"],
        "Academic Writing": [r"\bpublications?\b", r"\bpeer-?reviewed\b", r"\blatex\b", r"\bgrant\s+writing\b"],
    },
    "leadership_communication": {
        "Leadership": [r"\bpresident\b", r"\bvice\s+president\b", r"\bteam\s+lead\b", r"\bfounder\b", r"\bco-?founder\b"],
        "Public Speaking": [r"\bpublic\s+speaking\b", r"\bdebate\b", r"\bmodel\s+un\b", r"\bmun\b"],
        "Teaching/Mentoring": [r"\bteaching\s+assistant\b", r"\bmentor(?:ing|ship)?\b", r"\btutor(?:ing)?\b"],
        "Community Organizing": [r"\bvolunteer(?:ing|ed)?\b", r"\borganizer\b", r"\bnon-?profit\b", r"\bngo\b"],
    },
}

MAJOR_PATTERNS: list[tuple[str, str]] = [
    ("Computer Science", r"\bcomputer\s+science\b|\bcs\s+major\b|\bb\.?s\.?\s+in\s+cs\b"),
    ("Computer Engineering", r"\bcomputer\s+engineering\b"),
    ("Software Engineering", r"\bsoftware\s+engineering\b"),
    ("Data Science", r"\bdata\s+science\b"),
    ("Artificial Intelligence", r"\bartificial\s+intelligence\b"),
    ("Electrical Engineering", r"\belectrical\s+(?:and\s+electronics?\s+)?engineering\b"),
    ("Mechanical Engineering", r"\bmechanical\s+engineering\b"),
    ("Industrial Engineering", r"\bindustrial\s+engineering\b"),
    ("Biomedical Engineering", r"\bbiomedical\s+engineering\b"),
    ("Aerospace Engineering", r"\baerospace\s+engineering\b"),
    ("Mathematics", r"\bmathematics\b|\bapplied\s+math\b"),
    ("Physics", r"\bphysics\b"),
    ("Biology", r"\bbiology\b|\bmolecular\s+biology\b|\bbiochemistry\b"),
    ("Economics", r"\beconomics\b"),
    ("Finance", r"\bfinance\b"),
    ("Business Administration", r"\bbusiness\s+administration\b|\bmba\b|\bmanagement\b"),
    ("Design", r"\bgraphic\s+design\b|\bindustrial\s+design\b|\binteraction\s+design\b|\bhci\b"),
    ("Political Science", r"\bpolitical\s+science\b|\binternational\s+relations\b|\bpublic\s+policy\b"),
    ("Psychology", r"\bpsychology\b|\bcognitive\s+science\b|\bneuroscience\b"),
    ("Law", r"\blaw\b|\bll\.?b\.?\b|\bj\.?d\.?\b"),
    ("Environmental Science", r"\benvironmental\s+(?:science|engineering)\b"),
]

SPOKEN_LANGUAGES = [
    "English",
    "Turkish",
    "German",
    "French",
    "Spanish",
    "Italian",
    "Dutch",
    "Portuguese",
    "Arabic",
    "Russian",
    "Mandarin",
    "Chinese",
    "Japanese",
    "Korean",
    "Hindi",
    "Polish",
    "Swedish",
]

LOCATION_HINTS = [
    "Remote",
    "United States",
    "USA",
    "New York",
    "San Francisco",
    "Boston",
    "Seattle",
    "Austin",
    "California",
    "Canada",
    "Toronto",
    "United Kingdom",
    "UK",
    "London",
    "Europe",
    "EU",
    "Germany",
    "Berlin",
    "Munich",
    "Netherlands",
    "Amsterdam",
    "France",
    "Paris",
    "Switzerland",
    "Zurich",
    "Spain",
    "Italy",
    "Sweden",
    "Turkey",
    "Türkiye",
    "Istanbul",
    "Ankara",
    "Izmir",
    "Singapore",
    "Japan",
    "Tokyo",
    "India",
    "Australia",
]

ACTIVITY_PATTERNS: list[tuple[str, str]] = [
    ("Hackathons", r"\bhackathons?\b|\bmlh\b|\bdevpost\b"),
    ("Competitive Programming", r"\bcompetitive\s+programming\b|\bicpc\b|\bcodeforces\b|\bleetcode\b"),
    ("Open Source", r"\bopen[- ]source\b|\bgsoc\b|\bgithub\s+contributor\b"),
    ("Academic Research", r"\bresearch\s+(?:assistant|intern|lab)\b|\bpublication\b|\bpaper\b|\barxiv\b"),
    ("Student Clubs", r"\bstudent\s+(?:club|society|chapter|organization)\b|\bieee\b|\bacm\b|\bgdsc\b"),
    ("Volunteering", r"\bvolunteer(?:ing|ed)?\b|\bcommunity\s+service\b|\bngo\b"),
    ("Debate / Model UN", r"\bmodel\s+(?:united\s+nations|un)\b|\bmun\b|\bdebate\b"),
    ("Startups / Entrepreneurship", r"\bstartup\b|\bentrepreneurship\b|\bincubator\b|\baccelerator\b"),
    ("Teaching / Tutoring", r"\bteaching\s+assistant\b|\btutor\b|\bmentor\b"),
]

DOMAIN_SIGNALS: dict[str, list[str]] = {
    "software_engineering": [
        "Python", "JavaScript", "TypeScript", "Java", "C++", "Go", "Rust",
        "React", "Next.js", "Node.js", "FastAPI", "Django", "Spring Boot",
        "Docker", "Kubernetes", "AWS", "GCP", "REST API", "GraphQL",
    ],
    "ai_ml": [
        "Machine Learning", "Deep Learning", "PyTorch", "TensorFlow",
        "scikit-learn", "NLP", "LLMs", "Computer Vision",
    ],
    "data_science": [
        "Pandas", "NumPy", "Data Analysis", "SQL", "Spark", "Statistics", "R",
    ],
    "cybersecurity": ["Cybersecurity", "Networking", "Linux"],
    "hardware_robotics": [
        "Embedded Systems", "ROS", "Robotics", "FPGA/Verilog",
        "CAD/SolidWorks", "PCB Design", "Control Systems", "MATLAB",
    ],
    "product_design": ["UI/UX Design", "Figma", "Product Management", "Graphic Design"],
    "finance_quant": ["Financial Modeling", "Quantitative Finance", "Excel", "Consulting"],
    "biotech_health": ["Bioinformatics", "Wet Lab"],
    "climate_energy": ["Climate/Sustainability"],
    "policy_social_impact": ["Policy & Research", "Community Organizing", "Public Speaking"],
    "research_academia": ["Academic Writing", "Teaching/Mentoring"],
}


def extract_text_from_file(path: str | Path) -> str:
    """Extract plain text from PDF, DOCX, TXT, or Markdown CV files."""
    file_path = Path(path).expanduser().resolve()
    if not file_path.exists():
        raise FileNotFoundError(f"CV file not found: {file_path}")
    if not file_path.is_file():
        raise ValueError(f"CV path is not a file: {file_path}")

    suffix = file_path.suffix.lower()
    if suffix in {".txt", ".md", ".markdown", ".rst", ".csv", ".tex"}:
        return file_path.read_text(encoding="utf-8", errors="replace")

    if suffix == ".pdf":
        return _extract_pdf_text(file_path)

    if suffix == ".docx":
        return _extract_docx_text(file_path)

    # Best-effort plain text fallback for unknown extensions
    return file_path.read_text(encoding="utf-8", errors="replace")


def _extract_pdf_text(file_path: Path) -> str:
    try:
        from pypdf import PdfReader  # type: ignore[import-not-found]

        reader = PdfReader(str(file_path))
        pages = [page.extract_text() or "" for page in reader.pages]
        text = "\n".join(pages).strip()
        if text:
            return text
    except ImportError:
        pass

    pdftotext = shutil.which("pdftotext")
    if pdftotext:
        proc = subprocess.run(
            [pdftotext, str(file_path), "-"],
            capture_output=True,
            text=True,
            check=False,
        )
        if proc.returncode == 0 and proc.stdout.strip():
            return proc.stdout

    raise RuntimeError(
        "Unable to read PDF CV: install 'pypdf' (pip install -e .) or ensure 'pdftotext' is available."
    )


def _extract_docx_text(file_path: Path) -> str:
    try:
        import docx  # type: ignore[import-not-found]

        document = docx.Document(str(file_path))
        parts = [p.text for p in document.paragraphs if p.text.strip()]
        for table in document.tables:
            for row in table.rows:
                row_text = " | ".join(cell.text.strip() for cell in row.cells if cell.text.strip())
                if row_text:
                    parts.append(row_text)
        return "\n".join(parts)
    except Exception:
        # Zero-dependency fallback: parse word/document.xml directly from the DOCX zip container
        with zipfile.ZipFile(file_path, "r") as zf:
            xml_bytes = zf.read("word/document.xml")
        root = ET.fromstring(xml_bytes)
        paragraphs: list[str] = []
        for elem in root.iter():
            if elem.tag.endswith("}p"):
                texts = [t.text for t in elem.iter() if t.tag.endswith("}t") and t.text]
                if texts:
                    paragraphs.append("".join(texts))
        return "\n".join(paragraphs)


def parse_cv_text(text: str, source_file: str | None = None) -> CandidateProfile:
    """Parse raw CV text into a structured CandidateProfile."""
    cleaned = text.strip()
    lower = cleaned.lower()

    email_match = re.search(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", cleaned)
    email = email_match.group(0) if email_match else None

    name = _infer_name(cleaned)
    education_level = _infer_education_level(lower)
    graduation_year = _infer_graduation_year(cleaned)
    majors = _extract_majors(lower)
    skills, skills_by_category = _extract_skills(cleaned)
    domains = _infer_domains(skills, majors, lower)
    spoken_languages = _extract_spoken_languages(cleaned)
    locations = _extract_locations(cleaned)
    prior_activities = _extract_activities(lower)
    experience_level = _infer_experience_level(lower, education_level, graduation_year)
    suggested_queries = _build_suggested_queries(domains, majors, skills)

    summary_parts: list[str] = []
    if education_level != "unknown":
        ed_str = education_level.replace("_", " ").title()
        if majors:
            ed_str += f" ({', '.join(majors[:2])})"
        if graduation_year:
            ed_str += f", class of {graduation_year}"
        summary_parts.append(ed_str)
    if domains:
        summary_parts.append("Domains: " + ", ".join(d.replace("_", " ") for d in domains[:4]))
    if skills:
        summary_parts.append("Top skills: " + ", ".join(skills[:8]))
    if locations:
        summary_parts.append("Location hints: " + ", ".join(locations[:3]))

    return CandidateProfile(
        source_file=source_file,
        name=name,
        email=email,
        education_level=education_level,
        majors=majors,
        graduation_year=graduation_year,
        experience_level=experience_level,
        skills=skills,
        skills_by_category=skills_by_category,
        domains=domains,
        spoken_languages=spoken_languages,
        locations=locations,
        prior_activities=prior_activities,
        suggested_queries=suggested_queries,
        raw_char_count=len(cleaned),
        summary="; ".join(summary_parts) if summary_parts else "General candidate profile extracted.",
    )


def parse_cv(cv_path: str | None = None, cv_text: str | None = None) -> CandidateProfile:
    """Parse a CV from either a file path or raw text."""
    if cv_path:
        text = extract_text_from_file(cv_path)
        return parse_cv_text(text, source_file=str(Path(cv_path).expanduser()))
    if cv_text and cv_text.strip():
        return parse_cv_text(cv_text, source_file=None)
    raise ValueError("Either 'cv_path' or non-empty 'cv_text' must be provided.")


def _infer_name(text: str) -> str | None:
    for raw_line in text.splitlines()[:6]:
        line = raw_line.strip().lstrip("#").strip()
        if not line or len(line) > 60:
            continue
        if "@" in line or "http" in line.lower() or any(ch.isdigit() for ch in line):
            continue
        if line.lower() in {"curriculum vitae", "resume", "cv", "profile", "summary"}:
            continue
        words = line.split()
        if 2 <= len(words) <= 4 and all(re.match(r"^[A-Za-zÀ-ÖØ-öø-ÿ.'-]+$", w) for w in words):
            return line
    return None


def _infer_education_level(
    lower: str,
) -> str:
    if re.search(r"\bph\.?d\.?\b|\bdoctoral\b|\bdoctorate\b", lower):
        return "phd"
    if re.search(r"\bm\.?s\.?c?\.?\b|\bmaster(?:'s|\s+of|\s+in)?\b|\bmba\b|\bm\.?eng\b", lower):
        return "masters"
    if re.search(
        r"\bb\.?s\.?c?\.?\b|\bb\.?a\.?\b|\bb\.?eng\b|\bbachelor(?:'s|\s+of|\s+in)?\b"
        r"|\bundergraduate\b|\bsophomore\b|\bjunior\b|\bsenior\b|\bfreshman\b|\buniversity\b",
        lower,
    ):
        return "undergraduate"
    if re.search(r"\bhigh\s+school\b|\bsecondary\s+school\b|\bap\s+computer\b|\bib\s+diploma\b", lower):
        return "high_school"
    return "unknown"


def _infer_graduation_year(text: str) -> int | None:
    grad_patterns = [
        r"(?:expected|graduation|graduating|class\s+of)\s*[:\-]?\s*(?:[A-Za-z]+\s+)?(202[4-9]|203[0-5])",
        r"(?:202[0-6])\s*[\-–—]\s*(202[5-9]|203[0-5])",
    ]
    for pat in grad_patterns:
        match = re.search(pat, text, flags=re.IGNORECASE)
        if match:
            return int(match.group(1))
    return None


def _extract_majors(lower: str) -> list[str]:
    found: list[str] = []
    for label, pattern in MAJOR_PATTERNS:
        if re.search(pattern, lower):
            found.append(label)
    return found


def _extract_skills(text: str) -> tuple[list[str], dict[str, list[str]]]:
    all_skills: list[str] = []
    by_category: dict[str, list[str]] = {}
    for category, skill_map in SKILL_TAXONOMY.items():
        cat_hits: list[str] = []
        for canonical, patterns in skill_map.items():
            if any(re.search(pat, text, flags=re.IGNORECASE) for pat in patterns):
                cat_hits.append(canonical)
                all_skills.append(canonical)
        if cat_hits:
            by_category[category] = cat_hits
    return all_skills, by_category


def _infer_domains(skills: list[str], majors: list[str], lower: str) -> list[str]:
    skill_set = set(skills)
    domain_scores: dict[str, int] = {}

    for domain, signals in DOMAIN_SIGNALS.items():
        hits = sum(1 for s in signals if s in skill_set)
        if hits:
            domain_scores[domain] = hits

    major_domain_map = {
        "Computer Science": "software_engineering",
        "Computer Engineering": "software_engineering",
        "Software Engineering": "software_engineering",
        "Data Science": "data_science",
        "Artificial Intelligence": "ai_ml",
        "Electrical Engineering": "hardware_robotics",
        "Mechanical Engineering": "hardware_robotics",
        "Aerospace Engineering": "hardware_robotics",
        "Biomedical Engineering": "biotech_health",
        "Biology": "biotech_health",
        "Finance": "finance_quant",
        "Economics": "finance_quant",
        "Business Administration": "finance_quant",
        "Design": "product_design",
        "Political Science": "policy_social_impact",
        "Law": "policy_social_impact",
        "Environmental Science": "climate_energy",
        "Physics": "research_academia",
        "Mathematics": "data_science",
    }
    for major in majors:
        mapped = major_domain_map.get(major)
        if mapped:
            domain_scores[mapped] = domain_scores.get(mapped, 0) + 2

    if "research" in lower or "thesis" in lower or "laboratory" in lower:
        domain_scores["research_academia"] = domain_scores.get("research_academia", 0) + 1
    if "security" in lower or "ctf" in lower:
        domain_scores["cybersecurity"] = domain_scores.get("cybersecurity", 0) + 1

    ranked = sorted(domain_scores.items(), key=lambda kv: (-kv[1], kv[0]))
    return [d for d, _ in ranked]


def _extract_spoken_languages(text: str) -> list[str]:
    found: list[str] = []
    for lang in SPOKEN_LANGUAGES:
        if re.search(rf"\b{re.escape(lang)}\b", text, flags=re.IGNORECASE):
            found.append(lang)
    return found


def _extract_locations(text: str) -> list[str]:
    # Prioritize top section of CV (header/contact/education) to avoid noise
    header_window = text[:1500]
    found: list[str] = []
    for loc in LOCATION_HINTS:
        if re.search(rf"\b{re.escape(loc)}\b", header_window, flags=re.IGNORECASE):
            normalized = "Turkey" if loc == "Türkiye" else loc
            if normalized not in found:
                found.append(normalized)
    return found


def _extract_activities(lower: str) -> list[str]:
    found: list[str] = []
    for label, pattern in ACTIVITY_PATTERNS:
        if re.search(pattern, lower):
            found.append(label)
    return found


def _infer_experience_level(
    lower: str,
    education_level: str,
    graduation_year: int | None,
) -> str:
    if education_level in {"high_school", "undergraduate", "masters", "phd"}:
        if graduation_year and graduation_year >= 2026:
            return "student"
        if "student" in lower or "intern" in lower or "undergraduate" in lower:
            return "student"
    if re.search(r"\b(?:5|6|7|8|9|10)\+?\s+years?\s+of\s+experience\b|\bsenior\s+engineer\b|\bstaff\s+engineer\b", lower):
        return "experienced"
    if re.search(r"\b(?:1|2|3)\+?\s+years?\s+of\s+experience\b|\bnew\s+grad\b", lower):
        return "early_career"
    return "student"


def _build_suggested_queries(
    domains: list[str],
    majors: list[str],
    skills: list[str],
) -> list[str]:
    queries: list[str] = []
    domain_queries = {
        "software_engineering": "software engineering intern",
        "ai_ml": "machine learning AI intern",
        "data_science": "data science analytics intern",
        "cybersecurity": "cybersecurity intern",
        "hardware_robotics": "robotics embedded hardware intern",
        "product_design": "product design UX intern",
        "finance_quant": "finance quantitative analyst intern",
        "biotech_health": "bioinformatics biotech research intern",
        "climate_energy": "climate sustainability fellowship",
        "policy_social_impact": "public policy social impact fellowship",
        "research_academia": "summer research fellowship REU",
    }
    for d in domains[:3]:
        q = domain_queries.get(d)
        if q and q not in queries:
            queries.append(q)
    if not queries and majors:
        queries.append(f"{majors[0]} intern")
    if not queries and skills:
        queries.append(" ".join(skills[:3]) + " intern")
    if not queries:
        queries.append("student internship fellowship")
    return queries
