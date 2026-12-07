# Công cụ calibration

Script và file in dùng cho quy trình calibration hệ thống (camera 4K, marker màu, MediaPipe).

| File | Dùng để |
| --- | --- |
| `calib_01_camera_intrinsic.py` | Đo méo ống kính bằng bàn cờ, xuất `camera_intrinsic.json` |
| `calib_02b_ba_diem_mau.py` | Căn camera vuông góc với đường đi bằng 3 điểm cách đều (cách chính) |
| `calib_02_kiem_tra_mat_phang.py` | Căn camera bằng bàn cờ (cách phụ) |
| `calib_03_kiem_tra_fps.py` | Đo FPS thật của webcam |
| `calib_04_phan_tich_sai_so.py` | Tính bias, MAE, RMSE, Bland–Altman, ICC từ file số liệu |
| `calib_05_quay_video.py` | Quay video gốc 4K, lưu thời điểm chụp từng khung (`timestamps.csv`) |
| `calib_06_chay_offline.py` | Chạy `gait-analysis/main.py` trên video đã quay, xuất góc gối từng khung |
| `mau_ghi_so_lieu_calib.csv` | Mẫu ghi số liệu cho script 04 |
| `tao_file_in.py`, `file_in/` | Tạo / chứa PDF để in: bàn cờ, 3 mục tiêu, mẫu góc chuẩn |

In mọi file trong `file_in/` đúng kích thước 100% (không "Fit to page"), rồi đo 2 thanh 100 mm trên trang để kiểm tra.

Script 06 cần chạy trong môi trường Python đang chạy được backend (`gait-analysis/`).
