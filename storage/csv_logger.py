import csv


class CSVLogger:
    def __init__(self, file_path, header):
        self.file_path = file_path
        self.file = open(file_path, mode="w", newline="", encoding="utf-8-sig")
        self.writer = csv.writer(self.file)
        self.writer.writerow(header)
        self.file.flush()

    def log_row(self, row):
        self.writer.writerow(row)
        self.file.flush()

    def close(self):
        if not self.file.closed:
            self.file.close()