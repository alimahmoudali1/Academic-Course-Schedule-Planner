"""NFR-01 load test: 50 logged-in students open the planner, timetable and summary pages.

Run it while the app is running (python run.py, or the Docker deployment), from the repository root:
    pip install locust
    locust -f tests/performance/locustfile.py --host http://127.0.0.1:5000 --headless -u 50 -r 10 -t 5m --csv docs/testing/nfr01

Pass (SRS NFR-01): the 95th percentile of each of the three pages is under 2000 ms and there are no failures.
The login and setup requests are named "setup: ..." so they can be ignored in the results.
"""
import re

from locust import HttpUser, between, task

EMAIL = "student@zewailcity.edu.eg"     # demo account from src/app/seed_data/users.csv
PASSWORD = "Student@2026"
CSRF = re.compile(r'name="csrf_token" value="([^"]+)"')
PLAN = re.compile(r'href="/plans/(\d+)"')
TERM = re.compile(r'<option value="(\d+)"')


class Student(HttpUser):
    wait_time = between(1, 3)

    def on_start(self):
        page = self.client.get("/login", name="setup: login page").text
        self.client.post("/login", name="setup: log in", data={
            "csrf_token": CSRF.search(page).group(1), "email": EMAIL, "password": PASSWORD,
        })
        found = PLAN.search(self.client.get("/plans", name="setup: my plans").text)
        if found:
            self.plan_id = found.group(1)
            return
        form = self.client.get("/plans/new", name="setup: new plan").text
        response = self.client.post("/plans", name="setup: create plan", data={
            "csrf_token": CSRF.search(form).group(1), "term_id": TERM.search(form).group(1),
        })
        self.plan_id = re.search(r"/plans/(\d+)", response.url).group(1)

    @task(3)
    def planner(self):
        self.client.get(f"/plans/{self.plan_id}", name="planner /plans/<id>")

    @task(2)
    def timetable(self):
        self.client.get(f"/plans/{self.plan_id}/timetable", name="timetable /plans/<id>/timetable")

    @task(2)
    def summary(self):
        self.client.get(f"/plans/{self.plan_id}/summary", name="summary /plans/<id>/summary")
