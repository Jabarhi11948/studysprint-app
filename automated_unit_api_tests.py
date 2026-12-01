import os
import tempfile
import unittest
from app import app, init_db


class StudySprintTestCase(unittest.TestCase):
    def setUp(self):
        self.db_fd, self.db_path = tempfile.mkstemp(suffix=".db")
        os.environ["DATABASE_PATH"] = self.db_path
        app.config["TESTING"] = True
        init_db()
        self.client = app.test_client()

    def tearDown(self):
        os.close(self.db_fd)
        if os.path.exists(self.db_path):
            os.remove(self.db_path)

    def test_health_endpoint(self):
        res = self.client.get("/api/health")
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.get_json()["status"], "healthy")

    def test_create_and_list_tasks(self):
        payload = {
            "title": "Architecture Diagram",
            "course": "CS-410",
            "due_date": "2026-12-05",
            "priority": "High",
        }
        create_res = self.client.post("/api/tasks", json=payload)
        self.assertEqual(create_res.status_code, 201)
        data = create_res.get_json()
        self.assertEqual(data["title"], "Architecture Diagram")
        self.assertFalse(data["completed"])

        list_res = self.client.get("/api/tasks")
        self.assertEqual(list_res.status_code, 200)
        tasks = list_res.get_json()
        self.assertEqual(len(tasks), 1)
        self.assertEqual(tasks[0]["course"], "CS-410")

    def test_validation_rejects_missing_fields(self):
        res = self.client.post("/api/tasks", json={"title": "Incomplete"})
        self.assertEqual(res.status_code, 400)

    def test_toggle_completion_and_delete(self):
        create_res = self.client.post(
            "/api/tasks",
            json={
                "title": "Unit Test Suite",
                "course": "CS-410",
                "due_date": "2026-12-07",
                "priority": "Medium",
            },
        )
        task_id = create_res.get_json()["id"]

        patch_res = self.client.patch(f"/api/tasks/{task_id}", json={"completed": True})
        self.assertEqual(patch_res.status_code, 200)
        self.assertTrue(patch_res.get_json()["completed"])

        del_res = self.client.delete(f"/api/tasks/{task_id}")
        self.assertEqual(del_res.status_code, 200)

        missing_res = self.client.delete(f"/api/tasks/{task_id}")
        self.assertEqual(missing_res.status_code, 404)


if __name__ == "__main__":
    unittest.main()