"""Narration of the AttendIQ documentary (investigation-board style, 16:9): one entry per scene."""

SCENES = [
    ("hook", "Every semester, universities lose hours to one ritual. The roll call. Names read out. Hands raised. "
             "And sometimes, a friend answers for someone who never came."),
    ("question", "So we asked one question. What if a classroom could take attendance by itself, and prove it?"),
    ("phones", "It began with two ordinary phones. One at the door. One watching the room. "
               "And a laptop in between, running the AI."),
    ("architecture", "Here is the architecture, in seven layers. Phones and cameras sense. Wi-Fi and MQTT connect. "
                     "The edge laptop runs the AI. Supabase stores every event. Its rule engine turns them into decisions. "
                     "The web portals show them. And professors and admins review together."),
    ("door", "At the door, every face is checked. Real, or a photo? Which student is it? "
             "Two face models must agree. Then: present, or late."),
    ("room", "Inside, the room camera looks again every five seconds, building a timeline of who is really there."),
    ("cloud", "No video ever leaves the room. Only small events travel, over MQTT, to the cloud, "
              "where a rule engine thinks every minute."),
    ("verify", "When the numbers don’t match, students must prove it on their phones. Their face. A liveness test. "
               "And the room’s secret code."),
    ("exit", "When someone walks out, the system waits, and looks again. Seen again means still here."),
    ("verdict", "At the end, one final count. Gone, with proof? Absent. Without proof? The professor decides. Never a guess."),
    ("pipeline", "And this is one class, from start to finish. At the start, the door marks who arrives. "
                 "Every five seconds, the room camera checks again. If more people sit than are marked, students verify. "
                 "Anyone who leaves is watched. Five minutes before the end, one final count. "
                 "Then the rule engine finalizes, and the report is ready."),
    ("result", "Our live test. Eight students. Eight correct decisions. No roll call. No proxies. "
               "AttendIQ. Attendance that asks for proof."),
]
