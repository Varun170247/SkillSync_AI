from normalizers.job_normalizer import deduplicate, normalize_greenhouse, normalize_lever


def test_normalizers_create_common_jobs_and_deduplicate():
    greenhouse = normalize_greenhouse({"jobs": [{
        "id": 42, "title": "Engineer", "content": "<p>Build things</p>",
        "location": {"name": "Remote"}, "absolute_url": "https://example/job/42",
        "departments": [{"name": "Engineering"}], "updated_at": "2026-01-01T00:00:00Z",
    }]}, "Example", "2026-01-02T00:00:00+00:00")
    lever = normalize_lever([{
        "id": "abc", "text": "Analyst", "description": "Analyze things", "categories": {"location": "NYC"},
        "hostedUrl": "https://jobs.example/abc", "applyUrl": "https://apply.example/abc",
    }], "Example", "2026-01-02T00:00:00+00:00")
    jobs = deduplicate(greenhouse + greenhouse + lever)
    assert len(jobs) == 2
    assert jobs[0].source == "greenhouse"
    assert jobs[0].description == "Build things"
    assert jobs[0].description_summary == "Build things"
    assert jobs[1].apply_url.endswith("/abc")


def test_summary_has_fallback_when_description_is_missing():
    jobs = normalize_lever([{"id": "missing", "text": "Data Engineer"}], "Example", "2026-01-02T00:00:00+00:00")
    assert jobs[0].description is None
    assert jobs[0].description_summary == "Data Engineer role at Example."