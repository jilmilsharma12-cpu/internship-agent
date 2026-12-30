"""Internship agent: fetch -> filter -> score -> report. It never applies for you."""
import csv, html, json, os, re
from datetime import date
import requests

CFG = json.load(open("config.json"))
INTERN = r"\b(interns?|internship|trainee|apprentice(ship)?)\b"
ROLES = r"data|analy|risk|credit|fraud|research|quant|machine learning|\bml\b|\bai\b|financ|invest|business intelligence|\bmis\b"
SKILLS = ["python", "sql", "excel", "power bi", "tableau", "statistics", "machine learning", "pandas"]
SCAM = r"registration fee|security deposit|training fee|pay to apply|refundable fee"

def get(url, **params):
    r = requests.get(url, params=params, timeout=30)
    r.raise_for_status()
    return r.json()

def clean(text):
    return re.sub(r"<[^>]+>", " ", html.unescape(text or ""))

def job(title, company, location, url, text, cred, pay=None):
    return dict(title=clean(title), company=company, location=location, url=url,
                text=clean(text), cred=cred, pay=pay)

def greenhouse(token, cred):
    data = get(f"https://boards-api.greenhouse.io/v1/boards/{token}/jobs", content="true")
    return [job(j["title"], token, j.get("location", {}).get("name", "Not specified"), j["absolute_url"], j.get("content"), cred)
            for j in data["jobs"]]

def lever(token, cred):
    data = get(f"https://api.lever.co/v0/postings/{token}", mode="json")
    out = []
    for j in data:
        cat = j.get("categories", {})
        text = j.get("descriptionPlain", "") + " " + " ".join(x.get("content", "") for x in j.get("lists", []))
        d = job(j["text"], token, cat.get("location", ""), j["hostedUrl"], text, cred)
        d["type"] = cat.get("commitment", "")
        out.append(d)
    return out

def adzuna(query):
    data = get("https://api.adzuna.com/v1/api/jobs/in/search/1", app_id=os.environ["ADZUNA_APP_ID"],
               app_key=os.environ["ADZUNA_APP_KEY"], what=query, results_per_page=50, max_days_old=30)
    return [job(j["title"], j.get("company", {}).get("display_name", "Unknown"),
                j.get("location", {}).get("display_name", ""), j["redirect_url"],
                j.get("description"), 8, j.get("salary_min")) for j in data["results"]]

def is_intern(j):
    return bool(re.search(INTERN, (j["title"] + " " + j.get("type", "")).lower()))

def relevant(j):
    return is_intern(j) and bool(re.search(ROLES, j["title"].lower()))

def score(j):
    t = (j["title"] + " " + j["text"]).lower()
    flags = []
    relevance = 25 if re.search(r"data|financ|risk|credit|fraud|quant", j["title"].lower()) else 15
    practical = min(20, 8 + 3 * len(re.findall(r"mentor|hands-on|real[- ]world|project|production", t)))
    hits = [s for s in SKILLS if s in t]
    skills = min(10, 2 * len(hits))
    if re.search(r"penultimate|pre-final|final[- ]year|\bmba\b|postgraduate|master'?s", t):
        eligibility = 0; flags.append("may not accept second-year students")
    elif re.search(rf"second[- ]year|2nd year|any year|{CFG['graduation_year']}", t):
        eligibility = 15
    else:
        eligibility = 7; flags.append("eligibility unverified")
    if re.search(r"unpaid", t):
        pay = 0; flags.append("unpaid: needs your approval")
    elif j["pay"] or re.search(r"stipend|₹", t):
        pay = 8
    else:
        pay = 4; flags.append("stipend not found")
    total = relevance + practical + j["cred"] + eligibility + skills + pay
    if re.search(SCAM, t):
        total = 0; flags.append("POSSIBLE SCAM: asks for money")
    return total, hits, flags

def main():
    sources = [(f"greenhouse:{k}", greenhouse, (k, v)) for k, v in CFG["greenhouse"].items()]
    sources += [(f"lever:{k}", lever, (k, v)) for k, v in CFG["lever"].items()]
    if os.getenv("ADZUNA_APP_ID"):
        sources += [(f"adzuna:{q}", adzuna, (q,)) for q in CFG["searches"]]
    else:
        print("Adzuna skipped (no API key set).")

    jobs, interns, ok = {}, {}, 0
    for name, fn, args in sources:
        try:
            found = fn(*args); ok += 1
            print(f"{name}: {len(found)} postings")
            interns.update({j["url"]: j for j in found if is_intern(j)})
            jobs.update({j["url"]: j for j in found if relevant(j)})
        except Exception as e:
            code = getattr(getattr(e, "response", None), "status_code", "")
            print(f"{name}: FAILED ({type(e).__name__} {code})")  # never print the URL: it can hold the API key
    if not ok:
        raise SystemExit("Every source failed; report not updated.")

    rows = []
    for j in jobs.values():
        total, hits, flags = score(j)
        label = ("Excellent" if total >= 85 else "Strong" if total >= 70 else
                 "Possible" if total >= 55 else "Low priority")
        rows.append([total, label, j["company"], j["title"], j["location"], ", ".join(hits), "; ".join(flags), j["url"]])
    rows.sort(key=lambda r: r[0], reverse=True)

    with open("results.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["score", "rating", "company", "title", "location", "skills", "flags", "url"])
        w.writerows(rows)
    with open("all_internships.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["matched", "company", "title", "location", "url"])
        w.writerows([url in jobs, j["company"], j["title"], j["location"], url] for url, j in interns.items())
    print(f"Internships found: {len(interns)}, data/finance matches: {len(jobs)}")
    print(f"{date.today()}: {len(rows)} matches saved to results.csv")

if __name__ == "__main__":
    main()
