import requests
import time
import html as _h


def esc(t):
    """HTML-escape user data. ALWAYS use on email from/subject/body before Telegram sends."""
    return _h.escape(str(t) if t is not None else "")


class TelegramAgent:
    def __init__(self, token, chat_id):
        self.token = token
        self.chat_id = str(chat_id)
        self._offset = None

    def _url(self, m):
        return "https://api.telegram.org/bot" + self.token + "/" + m

    def _post(self, m, d):
        r = requests.post(self._url(m), json=d, timeout=15)
        r.raise_for_status()
        return r.json()

    def _get(self, m, p=None):
        r = requests.get(self._url(m), params=p or {}, timeout=25)
        r.raise_for_status()
        return r.json()

    def send(self, text):
        resp = self._post("sendMessage", {
            "chat_id": self.chat_id,
            "text": text,
            "parse_mode": "HTML",
            "disable_web_page_preview": True
        })
        return resp.get("result", {}).get("message_id", 0)

    def send_buttons(self, text, buttons):
        resp = self._post("sendMessage", {
            "chat_id": self.chat_id,
            "text": text,
            "parse_mode": "HTML",
            "disable_web_page_preview": True,
            "reply_markup": {"inline_keyboard": buttons}
        })
        return resp.get("result", {}).get("message_id", 0)

    def edit_message(self, mid, text):
        try:
            self._post("editMessageText", {
                "chat_id": self.chat_id,
                "message_id": mid,
                "text": text,
                "parse_mode": "HTML",
                "disable_web_page_preview": True
            })
        except Exception:
            pass

    def answer_callback(self, cqid):
        try:
            self._post("answerCallbackQuery", {"callback_query_id": cqid})
        except Exception:
            pass

    def wait_for_callback(self, valid_data, timeout=300):
        deadline = time.time() + timeout
        params = {"timeout": 20, "allowed_updates": ["callback_query"]}
        if self._offset is not None:
            params["offset"] = self._offset
        while time.time() < deadline:
            params["timeout"] = min(20, max(1, int(deadline - time.time())))
            try:
                for u in self._get("getUpdates", params).get("result", []):
                    self._offset = u["update_id"] + 1
                    params["offset"] = self._offset
                    cq = u.get("callback_query")
                    if cq and cq.get("data") in valid_data:
                        return {
                            "data": cq["data"],
                            "callback_query_id": cq["id"],
                            "message_id": cq.get("message", {}).get("message_id", 0)
                        }
            except requests.exceptions.Timeout:
                pass
            except Exception:
                time.sleep(2)
        return None

    def ask_yes_no(self, question, yes_label="Yes", no_label="No", timeout=300):
        mid = self.send_buttons(question, [[
            {"text": yes_label, "callback_data": "yn_yes"},
            {"text": no_label, "callback_data": "yn_no"}
        ]])
        res = self.wait_for_callback(["yn_yes", "yn_no"], timeout=timeout)
        if res:
            self.answer_callback(res["callback_query_id"])
            yes = res["data"] == "yn_yes"
            suffix = "\n\nYou chose: Yes" if yes else "\n\nYou chose: No"
            self.edit_message(mid, question + suffix)
            return yes
        self.edit_message(mid, question + "\n\nNo response - timed out")
        return None

    def ask_slots(self, intro, slots, timeout=300):
        buttons = [
            [{"text": s["start"], "callback_data": "slot_" + str(i)}]
            for i, s in enumerate(slots)
        ]
        buttons.append([{"text": "Show more slots", "callback_data": "slot_more"}])
        mid = self.send_buttons(intro, buttons)
        valid = ["slot_" + str(i) for i in range(len(slots))] + ["slot_more"]
        res = self.wait_for_callback(valid, timeout=timeout)
        if res:
            self.answer_callback(res["callback_query_id"])
            if res["data"] == "slot_more":
                self.edit_message(mid, intro + "\n\nLoading more slots...")
                return -1
            idx = int(res["data"].split("_")[1])
            self.edit_message(mid, intro + "\n\nBooked: " + esc(slots[idx]["start"]))
            return idx
        self.edit_message(mid, intro + "\n\nTimed out")
        return None

    def test_connection(self):
        try:
            name = self._get("getMe").get("result", {}).get("first_name", "Bot")
            self.send(
                "LifeOS v2 Connected!\n" +
                "Bot: " + esc(name) + "\n" +
                "Monitoring: krithikeswaranmk@gmail.com\n" +
                "Tap buttons to approve/reject actions."
            )
            return True
        except Exception as ex:
            print("  Telegram failed: " + str(ex))
            return False
