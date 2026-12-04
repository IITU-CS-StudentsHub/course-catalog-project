#!/usr/bin/env python3
"""check_all.py — end-to-end checks against a running stack (QA-01..QA-04).

Usage:  python check_all.py            (API_URL, WEB_URL, MAX_VIDEO_MB from the environment)
Dependencies: httpx, websockets only.  Every check prints `ok` or `FAIL`, a description and
the observed fact; the last line is `N of N as expected`; the exit code is 0 only if all passed.

Repeatable: test users and courses get unique names (check-<random>); demo data is not changed;
test courses are deleted at the end.
"""

from __future__ import annotations

import os
import re
import secrets
import sys
import time
from pathlib import Path
from typing import Any

import httpx

API_URL = os.environ.get("API_URL", "http://localhost:8000").rstrip("/")
WEB_URL = os.environ.get("WEB_URL", "http://localhost:3000").rstrip("/")
FRONTEND_ORIGIN = os.environ.get("FRONTEND_ORIGIN", WEB_URL)
ADMIN_EMAIL = os.environ.get("CHECK_ADMIN_EMAIL", "admin@example.com")
ADMIN_PASSWORD = os.environ.get("CHECK_ADMIN_PASSWORD", "admin-demo-password")
PROBLEM_BASE = "https://example.com/problems/"
MAX_VIDEO_MB = int(os.environ.get("MAX_VIDEO_MB", "50"))
SEED_DIR = Path(__file__).resolve().parent / "api" / "seed"
EVIL_ORIGIN = "https://evil.example"

RUN = secrets.token_hex(4)
PASSWORD = "correct-horse-battery-staple"  # 28 characters

# QA-03: routes open to everyone ("all" rows of Table 5.1). Everything else must answer 401.
PUBLIC = {
    ("GET", "/health"),
    ("POST", "/auth/register"),
    ("POST", "/auth/login"),
    ("GET", "/courses"),
    ("GET", "/courses/{course_id}"),
    ("GET", "/stats/courses"),
    ("GET", "/courses/{course_id}/lessons"),
}

api = httpx.Client(base_url=API_URL, timeout=20)
web = httpx.Client(base_url=WEB_URL, timeout=30, follow_redirects=False)

results: list[bool] = []
cleanup_courses: list[str] = []


# --- reporting ------------------------------------------------------------------------


def check(description: str, passed: bool, fact: Any = "") -> bool:
    results.append(bool(passed))
    mark = "ok  " if passed else "FAIL"
    fact_text = f" — {fact}" if fact != "" else ""
    print(f"{mark} {description}{fact_text}", flush=True)
    return bool(passed)


def section(title: str) -> None:
    print(f"\n== {title}", flush=True)


def ptype(res: httpx.Response) -> str:
    try:
        return str(res.json().get("type", "")).removeprefix(PROBLEM_BASE)
    except Exception:
        return ""


def is_problem(res: httpx.Response, status: int, slug: str | None = None) -> bool:
    ok = res.status_code == status and res.headers.get("content-type", "").startswith("application/problem+json")
    return ok and (slug is None or ptype(res) == slug)


def fact(res: httpx.Response) -> str:
    slug = ptype(res)
    return f"{res.status_code}{' ' + slug if slug else ''}"


# --- helpers ----------------------------------------------------------------------------


def bearer(token: str | None) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"} if token else {}


def email(tag: str) -> str:
    return f"check-{RUN}-{tag}@example.test"


def register(tag: str, name: str = "Check User") -> tuple[httpx.Response, str | None]:
    res = api.post("/auth/register", json={"email": email(tag), "name": name, "password": PASSWORD})
    token = res.json().get("access_token") if res.status_code == 201 else None
    return res, token


def login(addr: str, password: str) -> httpx.Response:
    return api.post("/auth/login", data={"username": addr, "password": password})


def token_for(addr: str, password: str) -> str:
    res = login(addr, password)
    if res.status_code != 200:
        print(f"FATAL: cannot sign in as {addr}: {res.status_code} {res.text[:200]}")
        sys.exit(2)
    return res.json()["access_token"]


def me(token: str) -> dict:
    return api.get("/me", headers=bearer(token)).json()


def gql(query: str, token: str | None = None, variables: dict | None = None) -> dict:
    res = api.post("/graphql", json={"query": query, "variables": variables or {}}, headers=bearer(token))
    try:
        return res.json()
    except Exception:
        return {"errors": [{"message": f"HTTP {res.status_code}"}]}


def gql_error(body: dict) -> str:
    errors = body.get("errors") or []
    return errors[0].get("message", "") if errors else ""


def new_course(admin: str, tag: str, **overrides) -> httpx.Response:
    course_id = f"check-{RUN}-{tag}"
    payload = {
        "id": course_id,
        "title": f"Check course {tag}",
        "description": "A temporary course created by check_all.py.",
        "credits": 3,
        "isElective": True,
        "level": "beginner",
    }
    payload.update(overrides)
    res = api.post("/courses", json=payload, headers=bearer(admin))
    if res.status_code == 201:
        cleanup_courses.append(res.json()["id"])
    return res


# --- checks -----------------------------------------------------------------------------


def check_health_and_headers() -> None:
    section("Health and frontend security headers (DEP-01, SEC-06)")
    res = api.get("/health")
    check("GET /health answers 200 {status: ok}", res.status_code == 200 and res.json().get("status") == "ok", res.status_code)

    for path in ("/", "/login"):
        res = web.get(path)
        csp = res.headers.get("content-security-policy", "")
        directives = {d.strip().split(" ")[0]: d.strip() for d in csp.split(";") if d.strip()}
        script_src = directives.get("script-src", "")
        good_csp = (
            "'nonce-" in script_src
            and "'unsafe-inline'" not in script_src
            and directives.get("object-src") == "object-src 'none'"
            and directives.get("base-uri") == "base-uri 'self'"
            and directives.get("frame-ancestors") == "frame-ancestors 'none'"
            and directives.get("media-src") == "media-src 'self'"
        )
        check(f"{path}: CSP with a nonce, no 'unsafe-inline' scripts, object-src/base-uri/frame-ancestors/media-src",
              good_csp, script_src[:60])
        nonce = re.search(r"'nonce-([^']+)'", script_src)
        check(f"{path}: the page scripts carry the CSP nonce",
              bool(nonce) and f'nonce="{nonce.group(1)}"' in res.text, "nonce found" if nonce else "no nonce")
        check(f"{path}: X-Content-Type-Options nosniff and Referrer-Policy strict-origin-when-cross-origin",
              res.headers.get("x-content-type-options") == "nosniff"
              and res.headers.get("referrer-policy") == "strict-origin-when-cross-origin",
              f"{res.headers.get('x-content-type-options')}, {res.headers.get('referrer-policy')}")


def check_openapi_matrix() -> None:
    section("Every non-public route needs a token (QA-03, SEC-01)")
    spec = api.get("/openapi.json").json()
    routes = [(m.upper(), p) for p, ops in spec["paths"].items() for m in ops if m in ("get", "post", "put", "patch", "delete")]
    missing_public = [r for r in PUBLIC if r not in routes]
    check("every PUBLIC route exists in /openapi.json", not missing_public, missing_public or f"{len(PUBLIC)} public")
    for method, path in sorted(routes):
        if (method, path) in PUBLIC:
            continue
        url = re.sub(r"\{[^}]+\}", "1", path)
        res = api.request(method, url, json={} if method in ("POST", "PUT", "PATCH") else None)
        check(f"{method} {path} without a token → 401", is_problem(res, 401), fact(res))


def check_registration_and_login() -> dict:
    section("Registration and sign-in (FR-03, SEC-02, SEC-03)")
    res, token_a = register("alice", "Alice Check")
    check("POST /auth/register → 201 with a token", res.status_code == 201 and bool(token_a), res.status_code)
    profile = me(token_a) if token_a else {}
    check("the new account is signed in right away as a student with a profile",
          profile.get("role") == "student" and profile.get("studentId") is not None, profile.get("role"))

    res, _ = register("alice")
    check("the same e-mail again → 409 email-taken", is_problem(res, 409, "email-taken"), fact(res))
    res = api.post("/auth/register", json={"email": email("alice").upper(), "name": "Upper", "password": PASSWORD})
    check("the same e-mail in another case → 409 email-taken", is_problem(res, 409, "email-taken"), fact(res))

    for length, expected in ((14, 422), (15, 201), (129, 422)):
        res = api.post("/auth/register", json={"email": email(f"pw{length}"), "name": "Len Check", "password": "x" * length})
        check(f"password of {length} characters → {expected}", res.status_code == expected, fact(res))
    res = api.post("/auth/register", json={"email": email("short"), "name": "A", "password": PASSWORD})
    check("a 1-character name → 422 with errors[{field: name}]",
          is_problem(res, 422) and any(e.get("field") == "name" for e in res.json().get("errors", [])), fact(res))
    # No orphan: the refused attempt left nothing behind, so the address is still free.
    res = api.post("/auth/register", json={"email": email("short"), "name": "Ab", "password": PASSWORD})
    check("after a refused registration the e-mail is still free (no orphan profile)", res.status_code == 201, res.status_code)
    res = api.post("/auth/register", json={"email": email("x"), "name": "Ab", "password": PASSWORD, "role": "admin"})
    check("an extra field (role) in registration → 422", is_problem(res, 422), fact(res))

    res = login(email("alice"), PASSWORD)
    check("sign-in with the right password → 200", res.status_code == 200 and "access_token" in res.json(), res.status_code)
    wrong = login(email("alice"), "wrong-password-123456")
    unknown = login(email("nobody"), "wrong-password-123456")
    same = (wrong.status_code == unknown.status_code == 401
            and wrong.json().get("detail") == unknown.json().get("detail")
            and ptype(wrong) == ptype(unknown))
    check("wrong password and unknown e-mail give the same status and text", same, f"{wrong.status_code}/{unknown.status_code}")
    res = login("' OR '1'='1", "x' OR '1'='1")
    check("SQL injection in the sign-in e-mail → 401, not 500", res.status_code == 401, res.status_code)

    _, _ = register("lock")
    codes = [login(email("lock"), f"wrong-password-{i:04d}").status_code for i in range(5)]
    sixth = login(email("lock"), PASSWORD)
    check("5 wrong passwords → 401 each", codes == [401] * 5, codes)
    check("the 6th attempt → 429 rate-limited with Retry-After",
          is_problem(sixth, 429, "rate-limited") and sixth.headers.get("retry-after", "").isdigit(),
          f"{fact(sixth)} Retry-After={sixth.headers.get('retry-after')}")

    _, token_b = register("bob", "Bob Check")
    return {"alice": token_a, "bob": token_b}


def check_catalog() -> None:
    section("Catalog parameters (FR-01, API-02, SEC-04, SEC-08)")
    for query, field in (("level=x", "level"), ("sort=x", "sort"), ("page_size=101", "page_size"),
                         ("page_size=0", "page_size"), ("page=0", "page")):
        res = api.get(f"/courses?{query}")
        ok = is_problem(res, 422) and any(e.get("field") == field for e in res.json().get("errors", []))
        check(f"GET /courses?{query} → 422 with errors[{{field: {field}}}]", ok, fact(res))
    res = api.get("/courses?page_size=100")
    check("GET /courses?page_size=100 → 200", res.status_code == 200, res.status_code)
    res = api.get("/courses?page_size=5&sort=title")
    total = res.headers.get("x-total-count", "")
    check("X-Total-Count is present and ≥ 12 (demo data)", total.isdigit() and int(total) >= 12, total)
    titles = [c["title"] for c in res.json()]
    check("sort=title orders by title", titles == sorted(titles), len(titles))
    res = api.get("/courses?is_elective=true&level=beginner&page_size=100")
    check("is_elective=true&level=beginner returns only such courses",
          res.status_code == 200 and all(c["isElective"] and c["level"] == "beginner" for c in res.json()),
          len(res.json()) if res.status_code == 200 else res.status_code)
    sql = api.get("/courses?page_size=100").headers.get("x-sql-queries", "?")
    check("GET /courses uses at most 3 SQL queries (API-05)", sql.isdigit() and int(sql) <= 3, sql)
    res = api.get("/courses", params={"q": "python", "page_size": 100})
    check("q=python finds the Python course by title or description",
          res.status_code == 200 and "python-basics" in [c["id"] for c in res.json()], fact(res))
    res = api.get("/courses", params={"q": "x"})
    check("q of 1 character → 422", is_problem(res, 422), fact(res))
    res = api.get("/courses", params={"q": "%_%", "page_size": 100})
    check("LIKE wildcards in q are escaped (no match-all)", res.status_code == 200 and res.json() == [], fact(res))
    for name in ("level", "sort"):
        res = api.get("/courses", params={name: "' OR '1'='1"})
        check(f"SQL injection in {name} → 422, not 500", res.status_code == 422, res.status_code)
    res = api.get("/courses", params={"q": "' OR '1'='1", "page_size": 100})
    check("SQL injection in q → an ordinary empty result, not 500 and not extra rows",
          res.status_code == 200 and res.json() == [], fact(res))

    res = api.get("/courses", headers={"Origin": FRONTEND_ORIGIN})
    expose = res.headers.get("access-control-expose-headers", "").lower()
    check("CORS exposes X-Total-Count to the frontend origin",
          res.headers.get("access-control-allow-origin") == FRONTEND_ORIGIN and "x-total-count" in expose, expose)
    res = api.options("/courses", headers={"Origin": EVIL_ORIGIN, "Access-Control-Request-Method": "GET"})
    check("a preflight from https://evil.example gets no Access-Control-Allow-Origin",
          "access-control-allow-origin" not in res.headers, res.status_code)
    res = api.get("/courses", headers={"Origin": FRONTEND_ORIGIN})
    check("CORS does not allow credentials", "access-control-allow-credentials" not in res.headers,
          res.headers.get("access-control-allow-credentials", "absent"))


def check_problem_details() -> None:
    section("Problem Details (API-01)")
    res = api.get("/courses/does-not-exist-" + RUN)
    check("unknown course → 404 course-not-found as application/problem+json", is_problem(res, 404, "course-not-found"), fact(res))
    res = api.delete("/health")
    check("wrong method → 405 as Problem Details", is_problem(res, 405), fact(res))
    res = api.get("/me", headers=bearer("not-a-jwt"))
    check("invalid token → 401 as Problem Details", is_problem(res, 401, "unauthorized"), fact(res))


def check_permissions(admin: str, users: dict) -> None:
    section("Permissions: roles and owners (Table 5.1, SEC-01, ADR-1)")
    alice, bob = users["alice"], users["bob"]
    alice_id = me(alice)["studentId"]
    bob_id = me(bob)["studentId"]

    res = new_course(alice, "by-student")
    check("student POST /courses → 403", is_problem(res, 403), fact(res))
    res = api.get("/enrollments", headers=bearer(alice))
    check("student GET /enrollments → 403", is_problem(res, 403), fact(res))
    res = api.post("/students", json={"name": "Nope", "email": email("nope")}, headers=bearer(alice))
    check("student POST /students → 403", is_problem(res, 403), fact(res))
    res = api.get("/enrollments", headers=bearer(admin))
    check("admin GET /enrollments → 200", res.status_code == 200, res.status_code)

    res = api.get(f"/students/{alice_id}", headers=bearer(alice))
    check("own profile GET /students/{id} → 200", res.status_code == 200, res.status_code)
    res = api.get(f"/students/{bob_id}", headers=bearer(alice))
    check("someone else's profile → 404 student-not-found", is_problem(res, 404, "student-not-found"), fact(res))
    res = api.get(f"/students/{bob_id}/enrollments", headers=bearer(alice))
    check("someone else's enrollments → 404", is_problem(res, 404, "student-not-found"), fact(res))
    res = api.get(f"/students/{bob_id}", headers=bearer(admin))
    check("admin reads any profile → 200", res.status_code == 200, res.status_code)

    course = new_course(admin, "perm").json()["id"]
    res = api.post("/enrollments", json={"courseId": course, "studentId": bob_id}, headers=bearer(alice))
    check("enrolling someone else → 404 student-not-found", is_problem(res, 404, "student-not-found"), fact(res))
    res = api.post("/enrollments", json={"courseId": course}, headers=bearer(alice))
    check("enrolling yourself → 201", res.status_code == 201, fact(res))
    enrollment_id = res.json().get("id") if res.status_code == 201 else 0
    res = api.post("/enrollments", json={"courseId": course}, headers=bearer(alice))
    check("enrolling again → 409 already-enrolled", is_problem(res, 409, "already-enrolled"), fact(res))
    res = api.post("/enrollments", json={"courseId": f"missing-{RUN}"}, headers=bearer(alice))
    check("enrolling in a missing course → 404 course-not-found", is_problem(res, 404, "course-not-found"), fact(res))
    res = api.get(f"/courses/{course}")
    check("the course shows enrolledCount = 1", res.json().get("enrolledCount") == 1, res.json().get("enrolledCount"))

    before = api.get(f"/courses/{course}").json()["likes"]
    res = api.post(f"/courses/{course}/like", headers=bearer(bob))
    check("a signed-in like → 200 and likes + 1", res.status_code == 200 and res.json().get("likes") == before + 1, fact(res))

    res = api.delete(f"/enrollments/{enrollment_id}", headers=bearer(bob))
    check("cancelling someone else's enrollment → 404 enrollment-not-found", is_problem(res, 404, "enrollment-not-found"), fact(res))
    res = api.delete(f"/courses/{course}", headers=bearer(admin))
    check("deleting a course with enrollments → 409 course-has-enrollments", is_problem(res, 409, "course-has-enrollments"), fact(res))
    res = api.delete(f"/enrollments/{enrollment_id}", headers=bearer(alice))
    check("the owner cancels the enrollment → 204", res.status_code == 204, res.status_code)
    res = api.delete(f"/enrollments/{enrollment_id}", headers=bearer(alice))
    check("cancelling again → 404", is_problem(res, 404, "enrollment-not-found"), fact(res))


def check_course_admin(admin: str) -> None:
    section("Course management (FR-07)")
    res = new_course(admin, "crud")
    check("admin POST /courses → 201", res.status_code == 201, fact(res))
    course = res.json().get("id", "")
    res = new_course(admin, "crud")
    check("the same id again → 409 course-id-taken", is_problem(res, 409, "course-id-taken"), fact(res))
    cases = [
        ("an id with capitals/underscore", {"id": f"Bad_{RUN}"}),
        ("an id longer than 64 characters", {"id": "a" * 65}),
        ("likes set by the client", {"id": f"check-{RUN}-likes", "likes": 100}),
        ("a 2-character title", {"id": f"check-{RUN}-t2", "title": "ab"}),
        ("an unknown level", {"id": f"check-{RUN}-lvl", "level": "expert"}),
        ("credits = 0", {"id": f"check-{RUN}-cr", "credits": 0}),
    ]
    for label, override in cases:
        payload = {"title": "Valid title", "description": "", "credits": 3, "isElective": False, "level": "beginner"}
        payload.update(override)
        res = api.post("/courses", json=payload, headers=bearer(admin))
        check(f"POST /courses with {label} → 422", is_problem(res, 422), fact(res))

    update = {"title": "Renamed check course", "description": "Updated.", "credits": 4, "isElective": False, "level": "advanced"}
    res = api.put(f"/courses/{course}", json=update, headers=bearer(admin))
    check("PUT /courses/{id} → 200 and the change is visible",
          res.status_code == 200 and api.get(f"/courses/{course}").json().get("title") == update["title"], fact(res))
    res = api.put(f"/courses/{course}", json={**update, "id": "other-id"}, headers=bearer(admin))
    check("PUT with an id in the body → 422 (the id does not change)", is_problem(res, 422), fact(res))
    res = api.put(f"/courses/missing-{RUN}", json=update, headers=bearer(admin))
    check("PUT a missing course → 404", is_problem(res, 404, "course-not-found"), fact(res))
    res = api.delete(f"/courses/{course}", headers=bearer(admin))
    check("DELETE a course without enrollments → 204", res.status_code == 204, res.status_code)
    res = api.get(f"/courses/{course}")
    check("the deleted course → 404", is_problem(res, 404, "course-not-found"), fact(res))
    if course in cleanup_courses:
        cleanup_courses.remove(course)


def check_xss_and_next(admin: str) -> None:
    section("XSS and safe redirects (SEC-05, SEC-07)")
    payload = "<script>alert(1)</script>"
    res = new_course(admin, "xss", description=payload)
    course = res.json().get("id", "")
    page = web.get(f"/courses/{course}")
    check("a <script> description is shown as text on the public page",
          page.status_code == 200 and "&lt;script&gt;alert(1)&lt;/script&gt;" in page.text and payload not in page.text,
          page.status_code)
    for bad in ("https://evil.example", "//evil.example", "/\\evil.example"):
        page = web.get("/login", params={"next": bad})
        match = re.search(r'name="next" value="([^"]*)"', page.text)
        value = match.group(1) if match else None
        check(f"/login?next={bad} keeps only an internal path", value is not None and value.startswith("/") and "evil" not in value, value)


def check_graphql(admin: str, users: dict) -> None:
    section("GraphQL permissions and limits (Table 5.1, SEC-09)")
    alice, bob = users["alice"], users["bob"]
    alice_id = me(alice)["studentId"]
    bob_id = me(bob)["studentId"]

    body = gql("{ courses(limit: 3) { id title enrolledCount } }")
    check("guest: courses with enrolledCount", "errors" not in body and len(body["data"]["courses"]) == 3, gql_error(body))
    body = gql("{ me { email } }")
    check("guest: me → error", bool(body.get("errors")), gql_error(body))
    body = gql("{ students(limit: 5) { id } }", alice)
    check("student: students → error", bool(body.get("errors")), gql_error(body))
    body = gql("{ enrollments(limit: 5) { id } }", alice)
    check("student: enrollments → error", bool(body.get("errors")), gql_error(body))
    body = gql("{ courses(limit: 1) { id enrollments { id } } }", alice)
    check("student: Course.enrollments → error", bool(body.get("errors")), gql_error(body))
    body = gql("query($id: ID!) { student(id: $id) { id name } }", alice, {"id": str(bob_id)})
    err = (body.get("errors") or [{}])[0]
    check("student: someone else's student(id) → an error, not empty data",
          bool(body.get("errors")) and (body.get("data") or {}).get("student") is None
          and err.get("extensions", {}).get("code") == "NOT_FOUND", gql_error(body))
    body = gql("query($id: ID!) { student(id: $id) { id email } }", alice, {"id": str(alice_id)})
    check("student: own student(id) with email", (body.get("data") or {}).get("student", {}).get("email") == email("alice"), gql_error(body))
    body = gql("{ students(limit: 101) { id } }", admin)
    check("admin: students(limit: 101) → error", bool(body.get("errors")), gql_error(body))
    body = gql("{ students(limit: 2) { id email } }", admin)
    check("admin: students with email", "errors" not in body and len(body["data"]["students"]) == 2, gql_error(body))

    course = new_course(admin, "gql").json()["id"]
    body = gql("mutation($c: ID!, $s: ID!) { enroll(input: {courseId: $c, studentId: $s}) { enrollment { id } userErrors { code } } }",
               alice, {"c": course, "s": str(bob_id)})
    check("enroll someone else → GraphQL error NOT_FOUND",
          (body.get("errors") or [{}])[0].get("extensions", {}).get("code") == "NOT_FOUND", gql_error(body))
    body = gql("mutation($c: ID!) { enroll(input: {courseId: $c}) { enrollment { id } userErrors { code } } }",
               alice, {"c": f"missing-{RUN}"})
    errors = ((body.get("data") or {}).get("enroll") or {}).get("userErrors", [])
    check("enroll in a missing course → userErrors course-not-found", [e["code"] for e in errors] == ["course-not-found"], errors)
    body = gql("mutation($c: ID!) { enroll(input: {courseId: $c}) { enrollment { id } userErrors { code } } }",
               alice, {"c": course})
    check("enroll yourself → enrollment", bool(((body.get("data") or {}).get("enroll") or {}).get("enrollment")), gql_error(body))
    body = gql("mutation($c: ID!) { likeCourse(id: $c) { course { likes } } }", None, {"c": course})
    check("guest: likeCourse → error", bool(body.get("errors")), gql_error(body))

    deep = "{ me { student { enrollments { course { enrollments { student { name } } } } } } }"
    body = gql(deep, admin)
    check("a query of depth 6 is rejected", "depth" in gql_error(body), gql_error(body)[:60])
    body = gql("{ me { student { enrollments { course { enrollments { id } } } } } }", admin)
    check("a query of depth 5 is accepted", "errors" not in body, gql_error(body)[:60])
    aliases = " ".join(f"a{i}: courses(limit: 1) {{ id }}" for i in range(11))
    body = gql("{ " + aliases + " }")
    check("a query with 11 aliases is rejected", "aliases" in gql_error(body), gql_error(body)[:60])

    # Clean up the GraphQL enrollment so the course can be deleted.
    mine = api.get(f"/students/{alice_id}/enrollments", headers=bearer(alice)).json()
    for item in mine:
        if item["courseId"] == course:
            api.delete(f"/enrollments/{item['id']}", headers=bearer(alice))


def sample(kind: str) -> bytes:
    """A real short clip from api/seed; if missing, the minimal signature the API accepts (QA-04)."""
    path = SEED_DIR / f"sample.{kind}"
    if path.is_file():
        return path.read_bytes()
    head = b"\x00\x00\x00\x20ftypisom" if kind == "mp4" else b"\x1a\x45\xdf\xa3"
    return head + b"\x00" * 2048


def chunks(total: int, first: bytes):
    """Streams `total` bytes without building them in memory (a chunked upload)."""
    yield first
    sent = len(first)
    block = b"\x00" * (256 * 1024)
    while sent < total:
        piece = block[: min(len(block), total - sent)]
        sent += len(piece)
        yield piece


def check_seed() -> None:
    section("Demo data (FR-08)")
    courses = api.get("/courses", params={"page_size": 100}).json()
    with_lessons = [c for c in courses if c["lessonsCount"] >= 3]
    check("at least 12 courses in the catalog", len(courses) >= 12, len(courses))
    check("at least 3 courses with 3+ lessons, at least 9 lessons with video",
          len(with_lessons) >= 3 and sum(c["lessonsCount"] for c in courses) >= 9,
          f"{len(with_lessons)} courses, {sum(c['lessonsCount'] for c in courses)} lessons")
    if with_lessons:
        lessons = api.get(f"/courses/{with_lessons[0]['id']}/lessons").json()
        check("each seeded course has a preview lesson", any(lesson["isPreview"] for lesson in lessons), len(lessons))


def check_lessons_and_video(admin: str, users: dict) -> None:
    section("Lessons and video upload (VID-01..03, VID-06, SEC-14)")
    alice, bob = users["alice"], users["bob"]
    course = new_course(admin, "video").json()["id"]

    res = api.post(f"/courses/{course}/lessons", json={"title": "Nope", "durationSeconds": 60}, headers=bearer(alice))
    check("student POST /courses/{id}/lessons → 403", is_problem(res, 403), fact(res))
    res = api.post(f"/courses/{course}/lessons", json={"title": "Bad", "durationSeconds": 0}, headers=bearer(admin))
    check("durationSeconds = 0 → 422", is_problem(res, 422), fact(res))
    res = api.post(f"/courses/missing-{RUN}/lessons", json={"title": "Lost", "durationSeconds": 5}, headers=bearer(admin))
    check("a lesson for a missing course → 404", is_problem(res, 404, "course-not-found"), fact(res))
    res = api.post(f"/courses/{course}/lessons", json={"title": "Lesson one", "durationSeconds": 90}, headers=bearer(admin))
    check("admin creates a draft lesson → 201, last position", res.status_code == 201 and res.json().get("position") == 1, fact(res))
    lesson = res.json().get("id", 0)
    preview = api.post(f"/courses/{course}/lessons", json={"title": "Preview lesson", "durationSeconds": 30, "isPreview": True},
                       headers=bearer(admin)).json().get("id", 0)

    res = api.get(f"/courses/{course}/lessons")
    check("a draft is not in the guest's lesson list", res.status_code == 200 and res.json() == [], res.json())
    res = api.get(f"/courses/{course}/lessons", headers=bearer(admin))
    check("admin sees drafts with videoStatus", [x.get("videoStatus") for x in res.json()] == ["draft", "draft"], fact(res))
    res = api.get(f"/lessons/{lesson}", headers=bearer(alice))
    check("a draft does not exist for a student → 404", is_problem(res, 404, "lesson-not-found"), fact(res))

    body = sample("mp4")
    res = api.put(f"/lessons/{lesson}/video", content=body)
    check("upload without a token → 401", is_problem(res, 401), fact(res))
    res = api.put(f"/lessons/{lesson}/video", content=body, headers=bearer(alice))
    check("upload by a student → 403", is_problem(res, 403), fact(res))
    res = api.put(f"/lessons/{10**12}/video", content=body, headers=bearer(admin))
    check("upload to a missing lesson → 404", is_problem(res, 404, "lesson-not-found"), fact(res))
    res = api.put(f"/lessons/{lesson}/video", content=b"<html><script>alert(1)</script></html>" * 10,
                  headers={**bearer(admin), "Content-Type": "video/mp4"})
    check("HTML disguised as MP4 → 415 unsupported-video-type", is_problem(res, 415, "unsupported-video-type"), fact(res))
    too_big = MAX_VIDEO_MB * 1024 * 1024 + 1024 * 1024
    res = api.put(f"/lessons/{lesson}/video", content=chunks(too_big, sample("mp4")[:16]), headers=bearer(admin))
    check(f"a streamed file over MAX_VIDEO_MB ({MAX_VIDEO_MB} MB) → 413 video-too-large",
          is_problem(res, 413, "video-too-large"), fact(res))
    res = api.put(f"/lessons/{lesson}/video", content=body,
                  headers={**bearer(admin), "Content-Disposition": 'attachment; filename="../../x.mp4"'})
    text = res.text
    check("a valid MP4 with a hostile file name → 200, no name, key or path in the response",
          res.status_code == 200 and res.json().get("hasVideo") and "x.mp4" not in text and "/data" not in text
          and "videoKey" not in text and "video_key" not in text, fact(res))
    res = api.put(f"/lessons/{lesson}/video", content=sample("webm"), headers=bearer(admin))
    check("a WebM upload replaces the video → 200 videoType webm",
          res.status_code == 200 and res.json().get("videoType") == "webm", fact(res))
    api.put(f"/lessons/{preview}/video", content=body, headers=bearer(admin))

    res = api.get(f"/courses/{course}/lessons")
    public = res.json()
    check("the lesson list for guests has public fields only",
          len(public) == 2 and set(public[0]) == {"id", "position", "title", "durationSeconds", "isPreview"}, sorted(public[0]) if public else public)
    info = api.get(f"/courses/{course}").json()
    check("the course shows lessonsCount and durationSeconds of ready lessons",
          info.get("lessonsCount") == 2 and info.get("durationSeconds") == 120, f"{info.get('lessonsCount')}, {info.get('durationSeconds')}")
    res = api.get(f"/lessons/{lesson}")
    check("guest GET /lessons/{id} → 401", is_problem(res, 401), fact(res))
    res = api.get(f"/lessons/{lesson}", headers=bearer(bob))
    check("a student without enrollment → 403 not-enrolled", is_problem(res, 403, "not-enrolled"), fact(res))
    res = api.get(f"/lessons/{preview}", headers=bearer(bob))
    check("a preview lesson is open to any signed-in user → 200", res.status_code == 200, fact(res))
    enrolled = api.post("/enrollments", json={"courseId": course}, headers=bearer(bob)).json().get("id")
    res = api.get(f"/lessons/{lesson}", headers=bearer(bob))
    check("an enrolled student opens the lesson → 200", res.status_code == 200 and res.json().get("hasVideo"), fact(res))
    api.delete(f"/enrollments/{enrolled}", headers=bearer(bob))

    res = api.put(f"/lessons/{lesson}", json={"title": "Lesson one renamed", "durationSeconds": 95, "position": 3},
                  headers=bearer(admin))
    check("PUT /lessons/{id} changes title, duration and position", res.status_code == 200 and res.json().get("position") == 3, fact(res))
    res = api.put(f"/lessons/{lesson}", json={"title": "x", "durationSeconds": 95}, headers=bearer(admin))
    check("PUT /lessons/{id} with a 1-character title → 422", is_problem(res, 422), fact(res))
    res = api.delete(f"/lessons/{lesson}", headers=bearer(admin))
    check("DELETE /lessons/{id} → 204", res.status_code == 204, res.status_code)
    res = api.get(f"/lessons/{lesson}", headers=bearer(admin))
    check("after deletion GET /lessons/{id} → 404", is_problem(res, 404, "lesson-not-found"), fact(res))

    section("Upload Route Handler on the frontend (VID-06, SEC-07)")
    res = web.put(f"/api/lessons/{preview}/video", content=body)
    check("PUT /api/lessons/{id}/video without a session → 401 (not a redirect)", res.status_code == 401, res.status_code)
    res = web.put(f"/api/lessons/{preview}/video", content=body, headers={"Origin": EVIL_ORIGIN, "Cookie": f"session={admin}"})
    check("the same with Origin: https://evil.example → 403", res.status_code == 403, res.status_code)
    res = web.put(f"/api/lessons/{preview}/video", content=body, headers={"Cookie": f"session={admin}"})
    check("the same without Origin → 403", res.status_code == 403, res.status_code)
    res = web.put(f"/api/lessons/{preview}/video", content=body, headers={"Origin": FRONTEND_ORIGIN, "Cookie": f"session={admin}"})
    check("the same-origin admin upload streams through to the API → 200", res.status_code == 200, res.status_code)


def cleanup(admin: str) -> None:
    enrollments = api.get("/enrollments", headers=bearer(admin)).json()
    for course in list(cleanup_courses):
        for item in enrollments:
            if item["courseId"] == course:
                api.delete(f"/enrollments/{item['id']}", headers=bearer(admin))
        api.delete(f"/courses/{course}", headers=bearer(admin))


def main() -> int:
    started = time.monotonic()
    print(f"API {API_URL} · WEB {WEB_URL} · run {RUN}")
    try:
        api.get("/health")
    except httpx.HTTPError as exc:
        print(f"FATAL: the API is not reachable: {exc}")
        return 2

    admin = token_for(ADMIN_EMAIL, ADMIN_PASSWORD)
    try:
        check_health_and_headers()
        check_openapi_matrix()
        users = check_registration_and_login()
        check_catalog()
        check_problem_details()
        check_permissions(admin, users)
        check_course_admin(admin)
        check_xss_and_next(admin)
        check_graphql(admin, users)
        check_seed()
        check_lessons_and_video(admin, users)
    finally:
        cleanup(admin)

    passed = sum(results)
    print(f"\n({time.monotonic() - started:.1f} s)")
    print(f"{passed} of {len(results)} as expected")
    return 0 if passed == len(results) else 1


if __name__ == "__main__":
    sys.exit(main())
