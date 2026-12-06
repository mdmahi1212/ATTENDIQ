"""Narration of the AttendIQ documentary (investigation-board style, 16:9): one entry per scene."""

SCENES = [
    ("hook", "Today, almost no university calls names. An app checks your phone, its Bluetooth and its location. "
             "But a phone is not a person. A friend can carry it into class, and a location can be faked."),
    ("question", "So we asked one question. What if a classroom could take attendance by itself, and prove it?"),
    ("phones", "A real classroom gets two high-resolution cameras with optical zoom. One at the door. One watching the room. "
               "We had no CCTV, so for our tests, two phones played the cameras. And a laptop in between runs the AI."),
    ("architecture", "Here is the architecture, in seven layers. Phones and cameras sense. Wi-Fi and MQTT connect. "
                     "The edge laptop runs the AI. Supabase stores every event. Its rule engine turns them into decisions. "
                     "The web portals show them. And professors and admins review together."),
    ("door", "At the door, every face is checked. Real, or a photo? Which student is it? "
             "Two face models must agree. Then: present, or late. A light at the door turns green, or red: please verify."),
    ("zoom", "But back-row faces are tiny. So the system searches the picture in tiles, and zooms into the head of every body "
             "it cannot read. With our phones, that is a digital zoom. With an optical-zoom camera, the lens zooms in for real, "
             "and even the last row becomes sharp."),
    ("room", "Inside, the room camera looks again every five seconds, building a timeline of who is really there. "
             "Missed at the door? The room camera marks you. A stranger in a seat? The professor is alerted."),
    ("cloud", "No video ever leaves the room. Only small events travel, over MQTT, to the cloud. "
              "If the Wi-Fi drops, the laptop keeps them and sends them later. In the cloud, a rule engine thinks every minute."),
    ("verify", "When the numbers don’t match, students prove it on their own registered phone. Their face. A liveness test. "
               "Then they tap their seat, and the room camera checks that someone is really sitting there. "
               "Camera blocked? A rotating room code is the backup."),
    ("exit", "When someone walks out, the room camera follows their body, even with the face turned away. "
             "Then it waits, and looks again. Seen again means still here."),
    ("verdict", "At the end, one final count. Gone, with proof? Absent. Without proof? The professor decides. Never a guess."),
    ("cheating", "So how does it stop cheating? A photo at the door fails the anti-spoof check. A friend's phone is refused. "
                 "A screenshot of the room code expires in twenty seconds. A fake location proves nothing on its own. "
                 "And tapping an empty seat fails, because the camera sees nobody there."),
    ("trust", "Faces stay on the laptop, as numbers, and are wiped after class. Every manual change is logged. "
              "Students can appeal. Professors get reports. And a local AI reviews each class, but it only recommends. People decide."),
    ("pipeline", "And this is one class, from start to finish. At the start, the door marks who arrives. "
                 "Every five seconds, the room camera checks again. If more people sit than are marked, students verify. "
                 "Anyone who leaves is watched. Five minutes before the end, one final count. "
                 "Then the rule engine finalizes, and the report is ready."),
    ("result", "Our live test. Eight students. Eight correct decisions. No proxies. No guessing. "
               "AttendIQ. Attendance that asks for proof."),
]
