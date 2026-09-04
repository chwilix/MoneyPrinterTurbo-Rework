import json
import os
import shutil
import tempfile
import unittest
from app.services import backlot_service
from app.utils import utils


class TestBacklotService(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.mkdtemp()
        self._orig_root_dir = utils.root_dir
        self._orig_storage_dir = utils.storage_dir
        self._orig_task_dir = utils.task_dir

        utils.root_dir = lambda: self.temp_dir
        utils.storage_dir = lambda sub="", create=False: os.path.join(self.temp_dir, "storage", sub)
        utils.task_dir = lambda sub="": os.path.join(self.temp_dir, "storage", "tasks", sub)

        os.makedirs(os.path.join(self.temp_dir, "storage", "cache_videos"), exist_ok=True)
        os.makedirs(os.path.join(self.temp_dir, "storage", "tasks"), exist_ok=True)

    def tearDown(self):
        utils.root_dir = self._orig_root_dir
        utils.storage_dir = self._orig_storage_dir
        utils.task_dir = self._orig_task_dir
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    def test_get_backlot_dir(self):
        bdir = backlot_service.get_backlot_dir()
        self.assertTrue(os.path.isdir(bdir))
        vdir = backlot_service.get_backlot_videos_dir()
        self.assertTrue(os.path.isdir(vdir))

    def test_ingest_task_video_and_metadata(self):
        fake_video = os.path.join(self.temp_dir, "fake_final.mp4")
        with open(fake_video, "wb") as f:
            f.write(b"fake video data 12345")

        meta = backlot_service.ingest_task_video(
            task_id="task_test_12345",
            final_video_paths=[fake_video],
            params={"video_subject": "Test Backlot Video", "video_aspect": "9:16"},
            video_script="Bu bir test senaryosudur.",
            audio_duration=15.5,
        )

        self.assertIsNotNone(meta)
        self.assertEqual(meta["title"], "Test Backlot Video")
        self.assertEqual(meta["duration"], 15.5)
        self.assertEqual(meta["aspect"], "9:16")
        self.assertTrue(meta["id"])
        self.assertEqual(meta["task_id"], "task_test_12345")

        video_id = meta["id"]
        item_dir = os.path.join(backlot_service.get_backlot_videos_dir(), video_id)
        self.assertTrue(os.path.isfile(os.path.join(item_dir, "video.mp4")))
        self.assertTrue(os.path.isfile(os.path.join(item_dir, "metadata.json")))

        video_item = backlot_service.get_video(video_id)
        self.assertIsNotNone(video_item)
        self.assertEqual(video_item["id"], video_id)
        self.assertTrue(os.path.isfile(video_item["video_path"]))

    def test_cleanup_task_cache_safety(self):
        cache_dir = os.path.join(self.temp_dir, "storage", "cache_videos")
        os.makedirs(cache_dir, exist_ok=True)
        cache_file = os.path.join(cache_dir, "stock_clip_1.mp4")
        with open(cache_file, "wb") as f:
            f.write(b"raw stock clip")

        fake_video = os.path.join(self.temp_dir, "fake_final.mp4")
        with open(fake_video, "wb") as f:
            f.write(b"final backlot video")

        meta = backlot_service.ingest_task_video(
            task_id="task_cleanup_test",
            final_video_paths=[fake_video],
            params={"video_subject": "Safe Video"},
        )
        self.assertIsNotNone(meta)

        backlot_service.cleanup_task_cache("task_cleanup_test")

        self.assertFalse(os.path.isfile(cache_file))

        backlot_video_path = os.path.join(
            backlot_service.get_backlot_videos_dir(), meta["id"], "video.mp4"
        )
        self.assertTrue(os.path.isfile(backlot_video_path))

    def test_list_videos_and_search(self):
        fake_video = os.path.join(self.temp_dir, "fake_final.mp4")
        with open(fake_video, "wb") as f:
            f.write(b"data")

        backlot_service.ingest_task_video(
            task_id="task_apple",
            final_video_paths=[fake_video],
            params={"video_subject": "Apple Pie Recipe"},
            video_script="Elmalı turta tarifi",
        )
        backlot_service.ingest_task_video(
            task_id="task_space",
            final_video_paths=[fake_video],
            params={"video_subject": "Space Exploration"},
            video_script="Uzay yolculuğu hakkında",
        )

        videos = backlot_service.list_videos()
        self.assertEqual(len(videos), 2)

        apple_results = backlot_service.list_videos(query="apple")
        self.assertEqual(len(apple_results), 1)
        self.assertEqual(apple_results[0]["title"], "Apple Pie Recipe")

        space_results = backlot_service.list_videos(query="uzay")
        self.assertEqual(len(space_results), 1)
        self.assertEqual(space_results[0]["title"], "Space Exploration")

    def test_delete_video(self):
        fake_video = os.path.join(self.temp_dir, "fake_final.mp4")
        with open(fake_video, "wb") as f:
            f.write(b"data")

        meta = backlot_service.ingest_task_video(
            task_id="task_to_del",
            final_video_paths=[fake_video],
            params={"video_subject": "To Be Deleted"},
        )
        video_id = meta["id"]

        self.assertIsNotNone(backlot_service.get_video(video_id))
        deleted = backlot_service.delete_video(video_id)
        self.assertTrue(deleted)
        self.assertIsNone(backlot_service.get_video(video_id))

    def test_import_existing_tasks(self):
        task_dir = os.path.join(self.temp_dir, "storage", "tasks", "task_import_999")
        os.makedirs(task_dir, exist_ok=True)
        final_video = os.path.join(task_dir, "final-1.mp4")
        with open(final_video, "wb") as f:
            f.write(b"imported video data")

        with open(os.path.join(task_dir, "script.json"), "w", encoding="utf-8") as f:
            json.dump(
                {
                    "script": "Geçmişten gelen bir video",
                    "params": {"video_subject": "Geçmiş Video", "video_aspect": "9:16"},
                },
                f,
            )

        imported = backlot_service.import_existing_tasks()
        self.assertEqual(imported, 1)

        videos = backlot_service.list_videos()
        self.assertEqual(len(videos), 1)
        self.assertEqual(videos[0]["title"], "Geçmiş Video")


if __name__ == "__main__":
    unittest.main()