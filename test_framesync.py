"""Checks the sync decision logic. Run: .venv\\Scripts\\python test_framesync.py"""
from framesync import plan

state = {
    "same.jpg": {"id": "MY_1", "stamp": "10-1"},
    "edited.jpg": {"id": "MY_2", "stamp": "10-1"},
    "gone.jpg": {"id": "MY_3", "stamp": "10-1"},
    "deleted_on_tv.jpg": {"id": "MY_4", "stamp": "10-1"},
    "gone_both.jpg": {"id": "MY_5", "stamp": "10-1"},
}
files = {"same.jpg": "10-1", "edited.jpg": "11-2", "deleted_on_tv.jpg": "10-1", "new.png": "5-1"}
on_tv = {"MY_1", "MY_2", "MY_3", "MY_99"}  # MY_99: added by hand, not ours

keep, upload, delete = plan(files, state, on_tv)
assert keep == {"same.jpg": state["same.jpg"]}, keep
assert upload == ["deleted_on_tv.jpg", "edited.jpg", "new.png"], upload
assert sorted(delete) == ["MY_2", "MY_3"], delete  # never MY_99, never ids already gone from the TV

assert plan({}, {}, {"MY_99"}) == ({}, [], [])  # empty folder, fresh start: touch nothing
print("ok")
