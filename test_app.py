import os
import tempfile
import unittest
from app import create_app


class StudySprintTestCase(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self.temp_dir.name, "test_studysprint.db")
        self.app = create_app(db_path=self.db_path)
        self.client = self.app.test_client()

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_health_endpoint(self):
        res = self.client.get("/api/health")
        self.assertEqual(res.status_code, 200)
        data = res.get_json()
        self.assertEqual(data["status"], "healthy")
        self.assertEqual(data["database"], "connected")

    def test_create_and_list_tasks_ordered_by_completion_and_due_date(self):
        t1 = self.client.post(
            "/api/tasks",
            json={
                "title": "Later Task",
                "course": "CSC-4340",
                "due_date": "2026-12-10",
                "priority": "Medium",
            },
        )
        self.assertEqual(t1.status_code, 201)

        t2 = self.client.post(
            "/api/tasks",
            json={
                "title": "Earlier Task",
                "course": "MAT-2337",
                "due_date": "2026-12-02",
                "priority": "High",
            },
        )
        self.assertEqual(t2.status_code, 201)

        res = self.client.get("/api/tasks")
        self.assertEqual(res.status_code, 200)
        tasks = res.get_json()
        self.assertEqual(len(tasks), 2)
        self.assertEqual(tasks[0]["title"], "Earlier Task")
        self.assertEqual(tasks[1]["title"], "Later Task")

    def test_validation_errors(self):
        missing_title = self.client.post(
            "/api/tasks",
            json={"title": "", "course": "CSC-4340", "due_date": "2026-12-05", "priority": "High"},
        )
        self.assertEqual(missing_title.status_code, 400)

        bad_priority = self.client.post(
            "/api/tasks",
            json={"title": "Lab 1", "course": "CSC-4340", "due_date": "2026-12-05", "priority": "Urgent"},
        )
        self.assertEqual(bad_priority.status_code, 400)

    def test_toggle_completion_and_delete(self):
        created = self.client.post(
            "/api/tasks",
            json={"title": "Read Chapter 4", "course": "CSC-4340", "due_date": "2026-12-04", "priority": "Low"},
        ).get_json()
        task_id = created["id"]

        patched = self.client.patch(f"/api/tasks/{task_id}", json={"completed": True})
        self.assertEqual(patched.status_code, 200)
        self.assertTrue(patched.get_json()["completed"])

        deleted = self.client.delete(f"/api/tasks/{task_id}")
        self.assertEqual(deleted.status_code, 200)

        missing = self.client.delete(f"/api/tasks/{task_id}")
        self.assertEqual(missing.status_code, 404)

    def test_patch_nonexistent_returns_404(self):
        res = self.client.patch("/api/tasks/99999", json={"completed": True})
        self.assertEqual(res.status_code, 404)


if __name__ == "__main__":
    unittest.main()
