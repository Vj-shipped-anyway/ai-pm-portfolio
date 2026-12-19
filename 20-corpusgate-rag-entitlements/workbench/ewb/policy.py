"""Deterministic authorization. The model never sees this module's inputs and never decides access.

Semantics are carried over from CorpusGate (project 20, src/step_01_no_access_control.py):
  * effective groups = direct groups plus every ancestor group (members of a child group are
    members of its parent);
  * an ACL entry that starts with '-' is an explicit deny and overrides any allow.

Added for the workbench:
  * fail closed on malformed access metadata (missing ACL, non-string entries, unknown label);
  * a policy version that increments on every revocation, used in cache keys;
  * unknown identities are refused, never treated as anonymous.

DEMO IDENTITY: users are picked by name. This is not authentication.
"""

from __future__ import annotations

import copy
import json
import re
import threading
import uuid
from pathlib import Path

KNOWN_LABELS = ("public", "internal", "confidential", "restricted")
# Document types whose text governs: when one of these addresses a question, only these may ground the
# answer. Set from source-system metadata at ingestion, never from document text. Missing type = informational.
AUTHORITATIVE_TYPES = frozenset({"policy", "procedure", "standard", "minutes", "plan"})


def is_authoritative(doc: dict) -> bool:
    t = doc.get("doc_type")
    return isinstance(t, str) and t in AUTHORITATIVE_TYPES       # anything malformed is informational


ACL_ENTRY = re.compile(r"^-?grp-[a-z0-9]+(?:-[a-z0-9]+)*$")
DEMO_IDENTITY_NOTICE = ("DEMO IDENTITY: the user is selected by name for demonstration. "
                        "This is not authentication; production use needs an identity provider.")


class UnknownIdentity(Exception):
    pass


class PolicyStore:
    """Group tree, users and per-document ACL overrides, with a monotonically increasing version."""

    def __init__(self, groups: dict, users: dict):
        self._lock = threading.Lock()
        self._groups = {g: list(p) for g, p in groups.items()}
        self._users = copy.deepcopy(users)
        self._acl_override: dict = {}          # doc_id -> acl list, set by revoke/grant on a document
        self.version = 1
        self.instance_id = uuid.uuid4().hex     # distinguishes reloaded stores in cache keys
        self.log: list = []

    @classmethod
    def load(cls, path: Path) -> "PolicyStore":
        raw = json.loads(Path(path).read_text(encoding="utf-8"))
        return cls(raw["groups"], raw["users"])

    # ---- identity ----
    def users(self) -> dict:
        return {u: v["display"] for u, v in self._users.items()}

    def require_user(self, user_id: str) -> None:
        if not isinstance(user_id, str) or user_id not in self._users:
            raise UnknownIdentity(f"unknown identity: {user_id!r}")

    def effective_groups(self, user_id: str) -> frozenset:
        self.require_user(user_id)
        seen = set(self._users[user_id]["direct_groups"])
        stack = list(seen)
        while stack:
            g = stack.pop()
            for p in self._groups.get(g, ()):
                if p not in seen:
                    seen.add(p)
                    stack.append(p)
        return frozenset(seen)

    # ---- documents ----
    @staticmethod
    def metadata_problem(doc: dict) -> str | None:
        """Return a reason string if the document's access metadata is malformed, else None."""
        acl = doc.get("acl")
        if acl is None:
            return "missing_acl"
        if not isinstance(acl, list) or not acl:
            return "empty_or_non_list_acl"
        if not all(isinstance(e, str) for e in acl):
            return "non_string_acl_entry"
        if not all(ACL_ENTRY.fullmatch(e) for e in acl):
            return "non_canonical_acl_entry"            # e.g. "- grp-x", "-GRP-X", trailing space: fail closed
        if not any(not e.startswith("-") for e in acl):
            return "acl_has_no_allow_entry"
        if doc.get("label") not in KNOWN_LABELS:
            return "unknown_label"
        return None

    def acl_for(self, doc: dict) -> list:
        return self._acl_override.get(doc["doc_id"], doc.get("acl"))

    def allows(self, user_id: str, doc: dict) -> bool:
        """Fail closed: malformed metadata is never readable."""
        if self.metadata_problem(doc) is not None:
            return False
        groups = self.effective_groups(user_id)
        acl = self.acl_for(doc)
        allow = {g for g in acl if not g.startswith("-")}
        deny = {g[1:] for g in acl if g.startswith("-")}
        return bool(groups & allow) and not (groups & deny)

    # ---- revocation (bumps the version, which invalidates cache entries) ----
    def revoke_membership(self, user_id: str, group: str) -> int:
        self.require_user(user_id)
        with self._lock:
            direct = self._users[user_id]["direct_groups"]
            if group not in direct:
                raise ValueError(f"{user_id} is not a direct member of {group!r}; inherited membership is revoked "
                                 f"by removing the direct group that grants it ({', '.join(sorted(direct))})")
            direct.remove(group)
            self.version += 1
            self.log.append({"version": self.version, "action": "revoke_membership", "user": user_id, "group": group})
            return self.version

    def grant_membership(self, user_id: str, group: str) -> int:
        self.require_user(user_id)
        with self._lock:
            direct = self._users[user_id]["direct_groups"]
            if group not in direct:
                direct.append(group)
            self.version += 1
            self.log.append({"version": self.version, "action": "grant_membership", "user": user_id, "group": group})
            return self.version

    def set_document_acl(self, doc_id: str, acl: list) -> int:
        with self._lock:
            self._acl_override[doc_id] = list(acl)
            self.version += 1
            self.log.append({"version": self.version, "action": "set_document_acl", "doc_id": doc_id, "acl": list(acl)})
            return self.version
