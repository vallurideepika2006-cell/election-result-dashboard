import requests
import json
import os

BASE_URL = "https://election.we4shakthi.in"
DATA_FILE = "election_data.json"

class ElectionClient:
    def __init__(self):
        self.session = requests.Session()
        self.state = self.load_state()
        if "cookies" in self.state:
            self.session.cookies.update(self.state["cookies"])

    def load_state(self):
        if os.path.exists(DATA_FILE):
            with open(DATA_FILE, "r") as f:
                return json.load(f)
        return {
            "userId": None,
            "constituency": None,
            "votes": [],
            "booth_status": {},
            "batches_fetched": 0,
            "cookies": {}
        }

    def save_state(self):
        self.state["cookies"] = self.session.cookies.get_dict()
        with open(DATA_FILE, "w") as f:
            json.dump(self.state, f, indent=2)

    def register(self):
        res = self.session.get(f"{BASE_URL}/register")
        res.raise_for_status()
        data = res.json()
        self.state["userId"] = data.get("userId")
        self.state["constituency"] = data
        self.save_state()
        return data

    def join(self, user_id):
        res = self.session.get(f"{BASE_URL}/join", params={"userId": user_id})
        res.raise_for_status()
        data = res.json()
        self.state["userId"] = user_id
        self.state["constituency"] = data
        self.save_state()
        return data

    def get_candidate_map(self):
        """Maps any candidate ID/name from /register to (Candidate Name, Party)."""
        const = self.state.get("constituency") or {}
        candidates = const.get("candidates", [])
        mapping = {}
        for c in candidates:
            if isinstance(c, dict):
                cid = str(c.get("id") or c.get("candidateId") or c.get("_id") or c.get("name") or "")
                name = str(c.get("name") or c.get("candidateName") or c.get("candidate") or cid)
                party = str(c.get("party") or c.get("partyName") or c.get("symbol") or name)
                if cid:
                    mapping[cid] = {"candidate": name, "party": party}
                if name:
                    mapping[name] = {"candidate": name, "party": party}
        return mapping

    def fetch_next_batch(self, booth_id):
        b_key = str(booth_id)
        if self.state["booth_status"].get(b_key) == "DONE":
            return 0, "DONE", "Booth is already DONE. Try another booth."

        res = self.session.get(f"{BASE_URL}/get-next-batch", params={"boothId": booth_id})
        res.raise_for_status()
        data = res.json()

        raw_votes = []
        status_msg = ""
        if isinstance(data, list):
            raw_votes = data
        elif isinstance(data, dict):
            raw_votes = data.get("votes") or data.get("batch") or data.get("data") or []
            status_msg = str(data.get("status") or data.get("message") or "")
        elif isinstance(data, str):
            status_msg = data

        if raw_votes:
            cand_map = self.get_candidate_map()
            for v in raw_votes:
                if isinstance(v, dict):
                    raw_id = str(
                        v.get("candidateId")
                        or v.get("candidate_id")
                        or v.get("candidate")
                        or v.get("candidateName")
                        or v.get("party")
                        or "Unknown"
                    )
                    party_override = v.get("party") or v.get("partyName")
                else:
                    raw_id = str(v)
                    party_override = None

                mapped = cand_map.get(raw_id, {"candidate": raw_id, "party": party_override or raw_id})
                self.state["votes"].append({
                    "boothId": booth_id,
                    "candidate": str(mapped["candidate"]),
                    "party": str(party_override or mapped["party"])
                })

            self.state["batches_fetched"] = self.state.get("batches_fetched", 0) + 1
            self.state["booth_status"][b_key] = "COUNTING"
            self.save_state()
            return len(raw_votes), "COUNTING", f"Added {len(raw_votes)} votes from Booth {booth_id}."

        upper_status = status_msg.upper()
        if "DONE" in upper_status:
            self.state["booth_status"][b_key] = "DONE"
            self.save_state()
            return 0, "DONE", f"Booth {booth_id} is DONE! Try another booth."
        else:
            self.state["booth_status"][b_key] = "WAITING"
            self.save_state()
            return 0, "WAITING", f"Booth {booth_id} is waiting (not ready yet). Try another booth."
