import io
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient
from pypdf import PdfWriter

import app

SAMPLE = "Supplier: Kite Paper\nInvoice: KP-1\nPO: PO-204\nTotal: USD 1,250.00"


class ReviewTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        db = patch.object(app, "DB", Path(folder.name) / "test.db")
        db.start()
        self.addCleanup(db.stop)
        self.api = TestClient(app.app)
        self.addCleanup(self.api.close)

    def upload(self, source=SAMPLE, query=""):
        return self.api.post("/api/invoices" + query, content=source)

    def decide(self, key=1, action="approved", note="Checked PO"):
        return self.api.post(f"/api/invoices/{key}/decision", json={"action": action, "note": note})

    def test_approval_and_export(self):
        self.assertEqual(self.upload().json()["flags"], [])
        self.assertNotIn("KP-1", self.api.get("/api/export.csv").text)
        self.assertEqual(self.decide().status_code, 200)
        self.assertIn("KP-1,PO-204,1250.00", self.api.get("/api/export.csv").text)
        item = self.api.get("/api/invoices").json()["items"][0]
        self.assertEqual(item["evidence"]["total"], "Total: USD 1,250.00")
        self.assertEqual(len(item["history"]), 2)

    def test_duplicate_blocked(self):
        self.upload()
        self.assertIn("Duplicate", self.upload(SAMPLE.lower()).json()["flags"])
        self.assertEqual(self.decide(2).status_code, 409)

    def test_replacement_after_rejection(self):
        self.upload(SAMPLE.replace("1,250", "1,500"))
        self.assertEqual(self.decide().status_code, 409)
        self.assertEqual(self.decide(action="rejected").status_code, 200)
        self.assertEqual(self.upload().json()["flags"], [])

    def test_unknown_po(self):
        self.assertIn("Unknown PO", self.upload(SAMPLE.replace("204", "299")).json()["flags"])

    def test_supplier_mismatch(self):
        self.assertIn("Supplier mismatch", self.upload(SAMPLE.replace("Kite", "Other")).json()["flags"])
        self.assertEqual(self.decide().status_code, 409)

    def test_invalid_amount(self):
        for value in ["0", "-1", "12,34", "EUR 900", "12.123"]:
            self.assertEqual(self.upload(SAMPLE.replace("USD 1,250.00", value)).status_code, 422)

    def test_ambiguous_total(self):
        self.assertEqual(self.upload(SAMPLE + "\nTotal: 32").status_code, 422)

    def test_bad_input(self):
        self.assertEqual(self.upload(b"\xff").status_code, 422)
        self.assertEqual(self.upload(b"a" * 2000001).status_code, 413)

    def test_pdf_without_text(self):
        pdf, data = PdfWriter(), io.BytesIO()
        pdf.add_blank_page(250, 250)
        pdf.write(data)
        self.assertEqual(self.upload(data.getvalue()).status_code, 422)

    def test_decision_boundaries(self):
        self.assertEqual(self.decide().status_code, 404)
        self.upload()
        self.assertEqual(self.decide(note=" ").status_code, 422)
        self.decide()
        self.assertEqual(self.decide().status_code, 409)

    @patch.object(app, "MODEL", "test")
    @patch.object(app.httpx, "post")
    def test_local_model_contract(self, post):
        post.return_value.json.return_value = {"response": '{"supplier":0,"invoice":1,"po":2,"total":3}'}
        self.assertEqual(self.upload(SAMPLE.replace("Supplier", "Payee"), "?ai=true").status_code, 201)
        post.return_value.json.return_value = {"response": '{"supplier":100}'}
        self.assertEqual(self.upload(query="?ai=true").status_code, 422)

    def test_csv_formula(self):
        self.upload(SAMPLE.replace("KP-1", "=1+2"))
        self.decide()
        self.assertIn("'=1+2", self.api.get("/api/export.csv").text)


if __name__ == "__main__":
    unittest.main()
