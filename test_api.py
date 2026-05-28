import asyncio
import httpx
import os
import json

# ── 1. Define files ───────────────────────────────────────────────────────────
JD_CONTENT = """
Job Title: Senior Python Developer
Required Skills: Python, FastAPI, PostgreSQL, Git
Preferred Skills: Docker, AWS, Redis
Min Experience: 5 years
Description: We are looking for a Senior Python Developer with strong experience in FastAPI and PostgreSQL database systems. Experience with Docker and AWS is preferred.
"""

RESUME_JOHN = """
John Doe
Email: john.doe@email.com
Phone: +1 555-0199
Role: Senior Software Engineer
Experience: 6 years of Python development. Built high-scale backends using FastAPI and PostgreSQL database systems. Highly skilled with Git, Docker, and AWS.
Skills: Python, FastAPI, PostgreSQL, Git, Docker, AWS, Redis, Agile, SQL
"""

RESUME_ALICE = """
Alice Smith
Email: alice.smith@email.com
Phone: +1 555-0244
Role: Content Marketing Specialist
Experience: 3 years of digital marketing, content writing, SEO strategy, and social media management.
Skills: SEO, Copywriting, Google Analytics, Social Media Marketing, Content Strategy, Canva
"""

async def run_test():
    print("=" * 60)
    print("INFINX HR ANALYZER -- INTEGRATION TEST SUITE")
    print("=" * 60)

    # ── 2. Create temporary test files ───────────────────────────────────────
    print("\nGenerating mock JD & Resume files...")
    
    jd_path = "test_jd.txt"
    john_path = "test_resume_john.txt"
    alice_path = "test_resume_alice.txt"

    with open(jd_path, "w", encoding="utf-8") as f:
        f.write(JD_CONTENT)
    with open(john_path, "w", encoding="utf-8") as f:
        f.write(RESUME_JOHN)
    with open(alice_path, "w", encoding="utf-8") as f:
        f.write(RESUME_ALICE)

    print("Temp files created successfully.")

    # ── 3. Invoke API ───────────────────────────────────────────────────────
    url = "http://127.0.0.1:8000/api/v1/analyze"
    print(f"\nSending POST request to {url} ...")

    # Read files for multipart/form-data payload
    try:
        async with httpx.AsyncClient(timeout=60.0) as client:
            files = [
                ("jd", (os.path.basename(jd_path), open(jd_path, "rb"), "text/plain")),
                ("resumes", (os.path.basename(john_path), open(john_path, "rb"), "text/plain")),
                ("resumes", (os.path.basename(alice_path), open(alice_path, "rb"), "text/plain")),
            ]

            response = await client.post(url, files=files)
            
            # Close the opened files
            for _, f_tuple in files:
                f_tuple[1].close()

            if response.status_code != 200:
                print(f"API Error: HTTP {response.status_code}")
                print(response.text)
                return

            result = response.json()
            
            # ── 4. Print Ranked Candidates ─────────────────────────────────────
            print("\n" + "=" * 60)
            print("CANDIDATE RANKING RESULTS")
            print("=" * 60)
            print(f"Job Title Extracted: {result.get('job_title', 'N/A')}")
            print(f"Total Candidates: {result.get('total_candidates', 0)}")
            print("-" * 60)

            for cand in result.get("candidates", []):
                print(f"Rank #{cand['rank']}: {cand['name']}")
                print(f"  Final Score    : {cand['final_score']}% ({cand['category']})")
                print(f"  Semantic Match : {cand['semantic_score']}%")
                print(f"  Keyword Match  : {cand['keyword_score']}%")
                print(f"  Role & Exp     : {cand['current_role']} ({cand['years_experience']} yrs)")
                print(f"  Skills Matched : {', '.join(cand['skills_matched'])}")
                print(f"  Skills Missing : {', '.join(cand['skills_missing']) or 'None'}")
                print(f"  AI Assessment  : {cand['llm_reasoning'].strip()}")
                print("-" * 60)

    except Exception as e:
        print(f"Request failed: {e}")

    finally:
        # ── 5. Cleanup ────────────────────────────────────────────────────────
        print("\nCleaning up temporary test files...")
        for path in [jd_path, john_path, alice_path]:
            if os.path.exists(path):
                os.remove(path)
        print("Cleanup complete.")
        print("=" * 60)

if __name__ == "__main__":
    asyncio.run(run_test())
