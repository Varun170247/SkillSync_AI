from scripts.extract_seed_skills import extract_skills_from_text


def test_extract_skills_detects_core_tech_stack():
    text = (
        "We are hiring a Senior Data Engineer skilled in Python, SQL, and Apache Spark. "
        "Experience with Docker, Kubernetes, and AWS is required. Kafka and PostgreSQL are a plus."
    )
    skills = extract_skills_from_text(text)
    names = {s["name"] for s in skills}

    assert "Python" in names
    assert "SQL" in names
    assert "Apache Spark" in names
    assert "Docker" in names
    assert "Kubernetes" in names
    assert "AWS" in names
    assert "Apache Kafka" in names
    assert "PostgreSQL" in names


def test_extract_skills_ai_and_rag():
    text = "Join our team building LLM applications with RAG architectures and Qdrant vector databases."
    skills = extract_skills_from_text(text)
    names = {s["name"] for s in skills}

    assert "LLM" in names
    assert "RAG" in names
    assert "Qdrant" in names


def test_extract_skills_empty_or_no_match():
    assert extract_skills_from_text("") == []
    assert extract_skills_from_text("General office manager position with administrative duties.") == []
