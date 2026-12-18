from http.client import HTTPConnection
from pathlib import Path
import json
import os
import shutil
import sqlite3
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Thread
import unittest

from build_fullstack import compile_service
from service_store import AuditFailure, Store

ROOT=Path(__file__).resolve().parent
SOURCE=(ROOT/"examples"/"service.aic").read_text(encoding="utf-8")

class DurableAuditChecks(unittest.TestCase):
    def setUp(self):
        self.tmp=TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.state=Path(self.tmp.name)/"lab"
    def scenario(self,s):
        self.assertEqual(303,s.submit("citizen-a","طلب خيالي","e"*32))
        rid=s.visible("citizen-a")[0]["id"]
        self.assertEqual(404,s.approve("review-b",rid))
        self.assertEqual([],s.visible("review-b"))
        self.assertEqual(303,s.approve("review-a",rid))
        self.assertEqual(303,s.approve("review-a",rid))
        return rid
    def test_new_open_after_restart_persists_status_and_actor(self):
        s=Store(self.state)
        rid=self.scenario(s)
        anchor=s.checkpoint()
        s.db.close()
        s=Store(self.state,anchor)
        self.addCleanup(s.db.close)
        row=s.visible("citizen-a")[0]
        self.assertEqual((rid,"approved"),(row["id"],row["state"]))
        audit=[tuple(r) for r in s.db.execute("SELECT actor,action FROM audit ORDER BY id")]
        self.assertEqual([("citizen-a","submitted"),("citizen-a","viewed"),("review-a","approved"),("citizen-a","viewed")],audit)
    def test_cold_backup_restores_exact_verified_state(self):
        s=Store(self.state)
        self.scenario(s)
        anchor=s.checkpoint()
        s.db.close()
        backup=Path(self.tmp.name)/"restore"
        shutil.copytree(self.state,backup)
        recovered=Store(backup,anchor)
        self.addCleanup(recovered.db.close)
        self.assertEqual(anchor,recovered.checkpoint())
        self.assertEqual("approved",recovered.visible("review-a")[0]["state"])
    def test_plain_record_edit_rejected(self):
        s=Store(self.state)
        rid=self.scenario(s)
        s.db.close()
        with sqlite3.connect(self.state/"service.sqlite3") as db:
            db.execute("UPDATE requests SET title=? WHERE id=?",("نسخة تجريبية معدلة",rid))
        with self.assertRaisesRegex(AuditFailure,"AUDIT_RECORD"):
            Store(self.state)
    def test_audit_edit_rejected(self):
        s=Store(self.state)
        self.scenario(s)
        s.db.close()
        with sqlite3.connect(self.state/"service.sqlite3") as db:
            db.execute("UPDATE audit SET utc=? WHERE id=1",("2000-01-01",))
        with self.assertRaisesRegex(AuditFailure,"AUDIT_CHAIN"):
            Store(self.state)
    def test_tail_removal_detected_by_external_checkpoint(self):
        s=Store(self.state)
        self.scenario(s)
        s.visible("review-a")
        anchor=s.checkpoint()
        s.db.close()
        with sqlite3.connect(self.state/"service.sqlite3") as db:
            db.execute("DELETE FROM audit WHERE id=?",(anchor["events"],))
        unanchored=Store(self.state)
        self.assertEqual(anchor["events"]-1,unanchored.checkpoint()["events"])
        unanchored.db.close()
        with self.assertRaisesRegex(AuditFailure,"AUDIT_CHECKPOINT"):
            Store(self.state,anchor)
    def test_missing_key_never_silently_regenerated(self):
        s=Store(self.state)
        self.scenario(s)
        s.db.close()
        (self.state/"audit.key").unlink()
        with self.assertRaisesRegex(AuditFailure,"LAB_STATE_INCOMPLETE"):
            Store(self.state)
        self.assertFalse((self.state/"audit.key").exists())
    def test_invalid_key_fails_closed(self):
        s=Store(self.state)
        self.scenario(s)
        s.db.close()
        (self.state/"audit.key").write_bytes(b"x"*32)
        with self.assertRaisesRegex(AuditFailure,"AUDIT_CHAIN"): Store(self.state)
    def test_wrong_actor_never_views(self):
        s=Store(self.state);self.addCleanup(s.db.close)
        self.scenario(s)
        self.assertEqual([],s.visible("peer-a"))
        self.assertEqual([],s.visible("review-b"))
        out=[r[0] for r in s.db.execute("SELECT actor FROM audit WHERE action='viewed'")]
        self.assertEqual(["citizen-a"],out)
    def test_update_and_audit_rollback_together(self):
        s=Store(self.state);self.addCleanup(s.db.close)
        self.assertEqual(303,s.submit("citizen-a","عنوان وهمي","e"*32))
        rid=s.visible("citizen-a")[0]["id"]
        orig=s.append
        def interrupted(*_):raise OSError("simulated write interruption")
        s.append=interrupted
        with self.assertRaises(OSError):s.approve("review-a",rid)
        s.append=orig
        self.assertEqual("pending",s.visible("citizen-a")[0]["state"])
        self.assertEqual(0,s.db.execute("SELECT count(*) FROM audit WHERE action='approved'").fetchone()[0])
    def test_checkpoint_cli_refuses_overwrite_and_roundtrips(self):
        work=Path(self.tmp.name)
        gen=work/"service.py"
        gen.write_text(compile_service(SOURCE),encoding="utf-8")
        anchor=work/"independent.json"
        cmd=[sys.executable,"-I",str(gen),"--lab","--state-dir",str(self.state)]
        self.assertEqual(0,subprocess.run(cmd+["--write-checkpoint",str(anchor)],capture_output=True,timeout=3).returncode)
        self.assertEqual(0,json.loads(anchor.read_bytes())["events"])
        self.assertEqual(0,subprocess.run(cmd+["--check-only","--expected-checkpoint",str(anchor)],capture_output=True,timeout=3).returncode)
        self.assertEqual(2,subprocess.run(cmd+["--write-checkpoint",str(anchor)],capture_output=True,timeout=3).returncode)
    def test_audit_prohibits_public_permissions_on_key(self):
        s=Store(self.state);s.db.close()
        os.chmod(self.state/"audit.key",0o644)
        with self.assertRaisesRegex(AuditFailure,"LAB_STATE_PERMISSIONS"):Store(self.state)

if __name__=="__main__":
    unittest.main()
