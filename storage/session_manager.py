from datetime import datetime
from pathlib import Path

import config


class SessionManager:
    def __init__(self):
        self.session_id = self._generate_session_id()
        self.session_dir = config.RAW_DIR / self.session_id
        self.session_dir.mkdir(parents=True, exist_ok=True)

    def _generate_session_id(self):
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        return f"{config.SESSION_PREFIX}_{timestamp}"

    def get_frame_csv_path(self):
        return self.session_dir / config.FRAME_LOG_FILENAME

    def get_summary_csv_path(self):
        return self.session_dir / config.SUMMARY_LOG_FILENAME

    def get_session_dir(self):
        return self.session_dir