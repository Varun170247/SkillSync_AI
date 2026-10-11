-- SkillSync AI - Phase 2 Analytical Queries

-- 1. Top 20 Most Frequent In-Demand Skills Across All Job Postings
SELECT 
    s.name AS skill_name,
    s.category,
    COUNT(js.job_id) AS job_count,
    ROUND(COUNT(js.job_id) * 100.0 / (SELECT COUNT(*) FROM jobs), 2) AS percentage_of_all_jobs
FROM skills s
JOIN job_skills js ON s.skill_id = js.skill_id
GROUP BY s.skill_id, s.name, s.category
ORDER BY job_count DESC
LIMIT 20;

-- 2. Top Hiring Companies by Number of Active Postings
SELECT 
    c.name AS company_name,
    COUNT(j.job_id) AS total_jobs
FROM companies c
JOIN jobs j ON c.company_id = j.company_id
GROUP BY c.company_id, c.name
ORDER BY total_jobs DESC
LIMIT 15;

-- 3. Top Most Frequent Job Titles
SELECT 
    j.title,
    COUNT(*) AS title_count
FROM jobs j
GROUP BY j.title
ORDER BY title_count DESC
LIMIT 15;

-- 4. Top Skills Specifically Demanded for Engineering Roles
SELECT 
    s.name AS skill_name,
    COUNT(js.job_id) AS occurrences
FROM skills s
JOIN job_skills js ON s.skill_id = js.skill_id
JOIN jobs j ON js.job_id = j.job_id
WHERE j.title ILIKE '%Engineer%' OR j.title ILIKE '%Developer%'
GROUP BY s.skill_id, s.name
ORDER BY occurrences DESC
LIMIT 15;

-- 5. Top Skills for Data & AI Roles
SELECT 
    s.name AS skill_name,
    COUNT(js.job_id) AS occurrences
FROM skills s
JOIN job_skills js ON s.skill_id = js.skill_id
JOIN jobs j ON js.job_id = j.job_id
WHERE j.title ILIKE '%Data%' OR j.title ILIKE '%Machine Learning%' OR j.title ILIKE '%AI%'
GROUP BY s.skill_id, s.name
ORDER BY occurrences DESC
LIMIT 15;

-- 6. Remote vs Location Breakdown
SELECT 
    CASE 
        WHEN location ILIKE '%Remote%' THEN 'Remote'
        WHEN location IS NULL OR location = '' THEN 'Unspecified'
        ELSE 'On-site / Hybrid'
    END AS workplace_type,
    COUNT(*) AS job_count,
    ROUND(COUNT(*) * 100.0 / (SELECT COUNT(*) FROM jobs), 2) AS percentage
FROM jobs
GROUP BY workplace_type
ORDER BY job_count DESC;
