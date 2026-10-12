from __future__ import annotations

import pytest
from normalizers.skill_extractor import SkillExtractor, get_default_extractor


@pytest.fixture
def extractor():
    return get_default_extractor()


def test_aliases_extraction(extractor):
    # 'py' -> Python
    res_py = extractor.extract("Looking for a py backend developer")
    assert any(s["name"] == "Python" for s in res_py)

    # 'js' -> JavaScript
    res_js = extractor.extract("Looking for a js engineer")
    assert any(s["name"] == "JavaScript" for s in res_js)

    # 'postgres' -> PostgreSQL
    res_pg = extractor.extract("Experience with postgres and sql")
    assert any(s["name"] == "PostgreSQL" for s in res_pg)
    assert any(s["name"] == "SQL" for s in res_pg)

    # 'k8s' -> Kubernetes
    res_k8s = extractor.extract("Deploying microservices on k8s and docker")
    assert any(s["name"] == "Kubernetes" for s in res_k8s)
    assert any(s["name"] == "Docker" for s in res_k8s)


def test_case_insensitivity(extractor):
    texts = [
        "EXPERT IN PYTHON AND DOCKER",
        "expert in python and docker",
        "Expert In PyThOn and DoCkEr",
    ]
    for t in texts:
        skills = {s["name"] for s in extractor.extract(t)}
        assert "Python" in skills
        assert "Docker" in skills


def test_avoid_false_positives(extractor):
    # 'py' should not match inside 'copy', 'happy', or 'therapy'
    text_false_py = "The candidate must copy and paste data and maintain a happy therapy environment."
    skills_py = {s["name"] for s in extractor.extract(text_false_py)}
    assert "Python" not in skills_py

    # 'go' should not match inside 'good', 'outgoing', 'algorithm'
    text_false_go = "Looking for an outgoing developer with good algorithm skills."
    skills_go = {s["name"] for s in extractor.extract(text_false_go)}
    assert "Go" not in skills_go


def test_missing_and_empty_descriptions(extractor):
    assert extractor.extract(None) == []
    assert extractor.extract("") == []
    assert extractor.extract("   ") == []


def test_duplicate_skills_deduplication(extractor):
    # Mentioning multiple forms of the same skill should yield a single entry
    text = "We use Python, python scripts, and py daily for our Python backend."
    detected = extractor.extract(text)
    python_matches = [s for s in detected if s["name"] == "Python"]
    assert len(python_matches) == 1


def test_extractor_versioning(extractor):
    assert extractor.version == "1.0.0"
