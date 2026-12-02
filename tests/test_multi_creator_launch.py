"""Isolated ten-creator workflow checks; all agreements and content are synthetic.

These checks prove local isolation and persistence, not provider approval, writing
quality, live delivery, or production throughput. No owner workspace is opened.
"""
import hashlib
import io
import json
import os
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
import zipfile
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from unittest.mock import patch

from open_service_agents import collaboration as c, projects
from open_service_agents.pipeline import run_one
from open_service_agents.server import make_server
from open_service_agents.storage import Store


class MultiCreatorLaunchTests(unittest.TestCase):
    def setUp(self):
        # Do not inherit the operator's credentials, provider selection or flags.
        environment = patch.dict(os.environ, {"OSA_API_TOKEN": "synthetic-owner-token-" + "0" * 40}, clear=True)
        environment.start()
        self.addCleanup(environment.stop)
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.store = Store(self.temp.name)
        self.creators = []
        palettes = ("ocean", "forest", "clay", "violet", "amber", "slate")
        layouts = ("editorial", "field-notes", "studio", "workshop")
        kinds = ("notes", "caption", "transcript", "article")
        formats = ("ebook", "workbook", "course", "coaching")
        for index in range(10):
            marker = f"SYNTHETIC_CREATOR_{index:02d}"
            project = projects.save(self.store, {
                "name": marker, "profile_url": f"https://example.com/creator-{index}",
                "product_title": f"{marker} practical guide", "audience": f"{marker} beginners",
                "problem": f"Practice the {marker} technique", "format": formats[index % 4],
                "status": "agreed", "agreement_notes": "SYNTHETIC TEST AGREEMENT; NOT A REAL PARTNERSHIP",
                "notes": f"PRIVATE_OPERATOR_{index}",
                "design": {"palette": palettes[index % 6], "layout": layouts[index % 4],
                           "creator_label": marker},
                "creative_brief": {"voice": f"{marker} clear and encouraging"},
            })
            project = projects.source(self.store, {
                "project_id": project["id"], "version": project["version"],
                "title": f"{marker} owned source", "url": project["profile_url"],
                "kind": kinds[index % 4], "rights": "owned",
                "text": f"{marker}: prepare a small practice task, record the result, then review it.",
            })
            self.creators.append(project)

    def parallel(self, work, count):
        barrier = threading.Barrier(count)

        def start(index):
            barrier.wait(timeout=10)
            return work(index)

        with ThreadPoolExecutor(max_workers=count) as pool:
            return list(pool.map(start, range(count)))

    def test_concurrent_brief_saves_reject_stale_writes_and_persist_per_creator(self):
        def save(index):
            project = self.creators[index // 2]
            title = f"{project['name']} revision {index % 2}"
            try:
                c.save_brief(self.store, project["id"], {"version": project["version"], "product_title": title})
                return project["id"], title, "saved"
            except ValueError as exc:
                self.assertIn("changed", str(exc))
                return project["id"], title, "conflict"

        outcomes = self.parallel(save, 20)
        reopened = Store(self.temp.name)
        for original in self.creators:
            with self.subTest(creator=original["name"]):
                results = [row for row in outcomes if row[0] == original["id"]]
                self.assertCountEqual([row[2] for row in results], ["saved", "conflict"])
                winner = next(row[1] for row in results if row[2] == "saved")
                current = projects.get(reopened, original["id"])
                self.assertEqual(current["version"], original["version"] + 1)
                self.assertEqual(current["product_title"], winner)
                self.assertEqual(current["design"], original["design"])
                self.assertEqual(current["sources"], original["sources"])

    def test_creator_http_tokens_scope_writes_rotation_and_revocation(self):
        invitations = [c.invite(self.store, {"project_id": p["id"], "version": p["version"]})
                       for p in self.creators]
        server = make_server(self.store, port=0)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(server.server_close)
        self.addCleanup(thread.join, 5)
        self.addCleanup(server.shutdown)
        base = f"http://127.0.0.1:{server.server_port}"

        def request(token, path, body=None):
            req = urllib.request.Request(base + path,
                data=json.dumps(body).encode() if body is not None else None,
                headers={"Authorization": "Bearer " + token, "Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=10) as response:
                return json.load(response)

        for index, (project, invitation) in enumerate(zip(self.creators, invitations)):
            with self.subTest(creator=project["name"]):
                foreign = self.creators[(index + 1) % 10]
                token = invitation["token"]
                snap = request(token, "/creator-api/workspace?project_id=" + foreign["id"])
                self.assertEqual(snap["id"], project["id"])
                body = {"version": snap["version"], "project_id": foreign["id"],
                        "title": project["name"] + " extra", "text": project["name"] + " original example",
                        "authorized": True}
                result = request(token, "/creator-api/material", body)
                self.assertEqual(result["id"], project["id"])
                self.assertEqual(len(result["sources"]), 2)
                self.assertEqual(result["sources"][-1]["rights"], "permission")
                with self.assertRaises(urllib.error.HTTPError) as denied:
                    request(token, "/v1/creator-projects")
                self.assertEqual(denied.exception.code, 401)
                self.assertNotIn("PRIVATE_OPERATOR", json.dumps(result))
                self.assertNotIn(foreign["name"], json.dumps(result))

        first = projects.get(self.store, self.creators[0]["id"])
        replacement = c.invite(self.store, {"project_id": first["id"], "version": first["version"]})
        for obsolete in (invitations[0]["token"],):
            with self.assertRaises(urllib.error.HTTPError) as denied:
                request(obsolete, "/creator-api/workspace")
            self.assertEqual(denied.exception.code, 401)
        self.assertEqual(request(replacement["token"], "/creator-api/workspace")["id"], first["id"])
        c.revoke(self.store, {"project_id": first["id"], "version": first["version"]})
        with self.assertRaises(urllib.error.HTTPError) as denied:
            request(replacement["token"], "/creator-api/workspace")
        self.assertEqual(denied.exception.code, 401)
        for project, invitation in zip(self.creators[1:], invitations[1:]):
            self.assertEqual(request(invitation["token"], "/creator-api/workspace")["id"], project["id"])
        with self.store.connect() as db:
            persisted = json.dumps([dict(row) for row in db.execute("SELECT * FROM creator_access")])
        self.assertFalse(any(invitation["token"] in persisted for invitation in invitations))

    def test_ten_editions_exact_approvals_forks_and_downloads_stay_isolated(self):
        approved = []
        for project in self.creators:
            extra = c.add_material(self.store, project["id"], {
                "version": project["version"], "title": project["name"] + " original addition",
                "text": project["name"] + " supplied an original worked example.", "authorized": True,
            })
            job_id = projects.generate(self.store, {"id": project["id"], "version": extra["version"],
                                                   "provider": "demo"})["id"]
            self.assertEqual(run_one(self.store), job_id)
            snap = c.snapshot(self.store, project["id"])
            self.assertEqual(snap["draft"]["state"], "ready")
            self.assertEqual(snap["draft"]["provider"], "demo")
            current = c.approve(self.store, project["id"], {"version": snap["version"], "job_id": job_id,
                "digest": snap["draft"]["digest"], "note": "SYNTHETIC TEST APPROVAL ONLY"})
            self.assertTrue(current["draft"]["approved"])
            bundle = self.store.product_bundle(job_id)
            with zipfile.ZipFile(io.BytesIO(bundle)) as archive:
                html = archive.read("product.html").decode("utf-8")
            self.assertIn(project["name"], html)
            for other in self.creators:
                if other["id"] != project["id"]:
                    self.assertNotIn(other["name"], html)
            approved.append((current, job_id, hashlib.sha256(bundle).hexdigest()))

        for index, (snap, job_id, bundle_hash) in enumerate(approved):
            with self.subTest(creator=snap["name"]):
                foreign = approved[(index + 1) % 10]
                with self.assertRaises(ValueError):
                    c.approve(self.store, snap["id"], {"version": snap["version"], "job_id": foreign[1],
                        "digest": foreign[0]["draft"]["digest"], "note": "SYNTHETIC wrong-project approval"})
                original = self.store.job(job_id)["artifacts"]["chapter_1"]
                fork = projects.fork_edition(self.store, {"id": snap["id"], "version": snap["version"]})
                editable = c.snapshot(self.store, snap["id"])
                self.assertNotEqual(fork["job_id"], job_id)
                self.assertFalse(editable["draft"]["approved"])
                changed = c.edit_section(self.store, snap["id"], {
                    "version": editable["version"], "job_id": editable["draft"]["id"],
                    "digest": editable["draft"]["digest"], "stage": "chapter_1",
                    "artifact": {**original, "body": snap["name"] + " revised the practice example."},
                })
                self.assertFalse(changed["draft"]["approved"])
                self.assertIn(snap["name"], changed["draft"]["sections"]["chapter_1"]["body"])
                self.assertEqual(self.store.job(job_id)["artifacts"]["chapter_1"], original)
                with self.assertRaisesRegex(ValueError, "immutable"):
                    self.store.edit_artifact(job_id, "chapter_1", original)
                self.assertEqual(hashlib.sha256(self.store.product_bundle(job_id)).hexdigest(), bundle_hash)

    def test_concurrent_messages_and_meetings_retry_independently(self):
        # The same request keys can be retried and can also occur in other projects.
        def send(index):
            project = self.creators[index]
            message = {"body": project["name"] + " asks about pricing", "request_key": "shared-message-key-0001"}
            meeting = {"topic": project["name"] + " product review", "timezone": "Asia/Kolkata",
                       "preferences": "Next week, after school", "request_key": "shared-meeting-key-0001"}
            for _ in range(2):
                c.send_message(self.store, project["id"], message)
                c.request_meeting(self.store, project["id"], meeting)

        self.parallel(send, 10)
        reopened = Store(self.temp.name)
        dashboard = c.listing(reopened)
        self.assertEqual(len(dashboard["needs_answer"]), 10)
        self.assertEqual(len(dashboard["meetings"]), 10)
        meeting_ids = set()
        for project in self.creators:
            snap = c.snapshot(reopened, project["id"])
            creator_messages = [message for message in snap["messages"] if message["actor"] == "creator"]
            self.assertEqual(len(creator_messages), 1)
            self.assertTrue(creator_messages[0]["needs_owner"])
            self.assertEqual(creator_messages[0]["body"], project["name"] + " asks about pricing")
            self.assertEqual(len(snap["meetings"]), 1)
            self.assertEqual(snap["meetings"][0]["state"], "requested")
            self.assertIn(project["name"], snap["meetings"][0]["topic"])
            self.assertEqual(snap["assistant"], [])  # Financial terms never queue model negotiation.
            meeting_ids.add(snap["meetings"][0]["id"])
        self.assertEqual(len(meeting_ids), 10)

        first, second = self.creators[:2]
        first_snap = c.snapshot(reopened, first["id"])
        question = next(m for m in first_snap["messages"] if m["actor"] == "creator")
        second_question = next(m for m in c.snapshot(reopened, second["id"])["messages"] if m["actor"] == "creator")
        c.send_message(reopened, first["id"], {"body": "Synthetic operator reply", "reply_to": second_question["id"],
                                              "request_key": "foreign-reply-key-0001"}, actor="operator")
        self.assertTrue(next(m for m in c.snapshot(reopened, second["id"])["messages"]
                             if m["id"] == second_question["id"])["needs_owner"])
        c.send_message(reopened, first["id"], {"body": "Synthetic answer for the first creator", "reply_to": question["id"],
                                              "request_key": "local-reply-key-000001"}, actor="operator")
        self.assertEqual(len(c.listing(reopened)["needs_answer"]), 9)

        start = datetime.now(timezone.utc) + timedelta(days=2)
        decision = {"id": first_snap["meetings"][0]["id"], "version": first_snap["meetings"][0]["version"],
                    "state": "confirmed", "starts": start.isoformat(), "ends": (start + timedelta(minutes=30)).isoformat(),
                    "location": "https://example.com/synthetic-call"}
        with self.assertRaisesRegex(ValueError, "availability"):
            c.decide_meeting(reopened, decision)
        c.decide_meeting(reopened, {**decision, "availability_checked": True})
        second_meeting = c.snapshot(reopened, second["id"])["meetings"][0]
        with self.assertRaisesRegex(ValueError, "overlaps"):
            c.decide_meeting(reopened, {**decision, "id": second_meeting["id"], "version": second_meeting["version"],
                                       "availability_checked": True})
        self.assertEqual(len(c.listing(reopened)["meetings"]), 9)
        self.assertEqual(c.snapshot(reopened, second["id"])["meetings"][0]["state"], "requested")


if __name__ == "__main__":
    unittest.main()
