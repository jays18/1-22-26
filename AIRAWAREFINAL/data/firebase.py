# data/firebase.py
"""
Optional Firebase push helper.
Install firebase-admin and set FIREBASE_CRED and FIREBASE_DB_URL if you want to enable.
This is intentionally disabled unless configured.
"""
import os
_enabled = False
try:
    import firebase_admin
    from firebase_admin import credentials, db
    _enabled = True
except Exception:
    _enabled = False

def init(firebase_cred_json=None, db_url=None):
    if not _enabled:
        return False
    cred_path = firebase_cred_json or os.environ.get("FIREBASE_CRED")
    db_url = db_url or os.environ.get("FIREBASE_DB_URL")
    if not cred_path or not db_url:
        return False
    cred = credentials.Certificate(cred_path)
    firebase_admin.initialize_app(cred, {"databaseURL": db_url})
    return True

def push(path, payload):
    if not _enabled:
        return False
    try:
        ref = db.reference(path)
        ref.push(payload)
        return True
    except Exception:
        return False
