from collectors.scraper import WebScraperCollector
from normalizers.job_normalizer import deduplicate, normalize_scraped


class FakeHttp:
    def __init__(self, html: str):
        self.html = html
        self.calls = []

    def get_html(self, url: str, params=None):
        self.calls.append((url, params))
        return self.html


class FakeLogger:
    def info(self, *args):
        pass


def test_scraper_parses_html_listings():
    sample_html = """
    <html>
        <body>
            <ul class="jobs">
                <li class="job-listing">
                    <a href="/jobs/senior-backend-engineer"><h3>Senior Backend Engineer</h3></a>
                    <span class="location">San Francisco, CA</span>
                    <span class="department">Engineering</span>
                    <p class="description">We are seeking a Python expert with Kafka experience.</p>
                </li>
                <li class="job-listing">
                    <a href="/jobs/data-scientist"><h3>Data Scientist</h3></a>
                    <span class="location">Remote</span>
                    <span class="department">AI / ML</span>
                    <p class="description">Looking for PySpark and NLP skills.</p>
                </li>
            </ul>
        </body>
    </html>
    """
    http = FakeHttp(sample_html)
    collector = WebScraperCollector(http, FakeLogger())
    result = collector.collect({"name": "TestCorp", "career_url": "https://example.com/careers"})

    assert len(result["jobs"]) == 2
    assert result["jobs"][0]["title"] == "Senior Backend Engineer"
    assert result["jobs"][0]["location"] == "San Francisco, CA"
    assert result["jobs"][0]["department"] == "Engineering"
    assert result["jobs"][0]["url"] == "https://example.com/jobs/senior-backend-engineer"
    assert result["jobs"][1]["title"] == "Data Scientist"
    assert result["jobs"][1]["location"] == "Remote"


def test_scraper_parses_json_ld_schema():
    sample_html = """
    <html>
        <head>
            <script type="application/ld+json">
            {
                "@context": "https://schema.org",
                "@type": "JobPosting",
                "identifier": "job-101",
                "title": "Machine Learning Engineer",
                "description": "Build high scale RAG pipelines.",
                "datePosted": "2026-03-01T10:00:00Z",
                "employmentType": "FULL_TIME",
                "occupationalCategory": "Engineering",
                "jobLocation": {
                    "@type": "Place",
                    "address": {
                        "addressLocality": "New York",
                        "addressRegion": "NY"
                    }
                },
                "url": "https://example.com/jobs/ml-eng"
            }
            </script>
        </head>
        <body><h1>Careers</h1></body>
    </html>
    """
    http = FakeHttp(sample_html)
    collector = WebScraperCollector(http, FakeLogger())
    result = collector.collect({"name": "AIStartup", "career_url": "https://example.com/careers"})

    assert len(result["jobs"]) == 1
    assert result["jobs"][0]["source_job_id"] == "job-101"
    assert result["jobs"][0]["title"] == "Machine Learning Engineer"
    assert result["jobs"][0]["location"] == "New York"
    assert result["jobs"][0]["employment_type"] == "FULL_TIME"


def test_normalize_scraped_jobs():
    raw_payload = {
        "company": "TestCorp",
        "url": "https://example.com/careers",
        "jobs": [
            {
                "source_job_id": "job-1",
                "title": "Platform Engineer",
                "url": "https://example.com/jobs/job-1",
                "location": "Remote",
                "department": "Infrastructure",
                "description": "<p>Maintain Kubernetes clusters and PostgreSQL databases.</p>",
                "posted_at": "2026-02-15T00:00:00Z",
            }
        ]
    }
    jobs = normalize_scraped(raw_payload, "TestCorp", "2026-03-01T12:00:00+00:00")
    assert len(jobs) == 1
    job = jobs[0]
    assert job.source == "scraped"
    assert job.company == "TestCorp"
    assert job.title == "Platform Engineer"
    assert job.location == "Remote"
    assert job.description == "Maintain Kubernetes clusters and PostgreSQL databases."
    assert "Maintain Kubernetes" in job.description_summary
    assert job.job_id is not None

    deduped = deduplicate(jobs + jobs)
    assert len(deduped) == 1
