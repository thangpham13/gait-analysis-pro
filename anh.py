anh.py
import pandas as pd
import matplotlib.pyplot as plt

# Tạo dữ liệu từ bảng được cung cấp
data = {
    'Đối tượng': ['ĐT-01', 'ĐT-02', 'ĐT-03', 'ĐT-04', 'ĐT-05'],
    'Gập_Cái': [85.2, 91.3, 83.6, 89.7, 87.1],
    'Lực_Cái': [296.4, 342.8, 305.7, 338.5, 309.6],
    'Gập_Trỏ': [87.6, 92.5, 86.9, 91.2, 87.3],
    'Lực_Trỏ': [284.1, 328.6, 289.4, 312.3, 299.1]
}

df = pd.DataFrame(data)

# Thiết lập đồ thị
fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14, 6))

# Đồ thị 1: % Gập
ax1.plot(df['Đối tượng'], df['Gập_Cái'], marker='o', label='Ngón cái', linestyle='-', color='blue')
ax1.plot(df['Đối tượng'], df['Gập_Trỏ'], marker='s', label='Ngón trỏ', linestyle='--', color='green')
ax1.set_title('% Gập của Ngón cái và Ngón trỏ', fontsize=12, fontweight='bold')
ax1.set_ylabel('% Gập')
ax1.grid(True, linestyle='--', alpha=0.7)
ax1.legend()

# Đồ thị 2: Lực kẹp (g)
ax2.plot(df['Đối tượng'], df['Lực_Cái'], marker='o', label='Ngón cái', linestyle='-', color='red')
ax2.plot(df['Đối tượng'], df['Lực_Trỏ'], marker='s', label='Ngón trỏ', linestyle='--', color='orange')
ax2.set_title('Lực kẹp (g) của Ngón cái và Ngón trỏ', fontsize=12, fontweight='bold')
ax2.set_ylabel('Lực (g)')
ax2.grid(True, linestyle='--', alpha=0.7)
ax2.legend()

plt.tight_layout()
plt.savefig('trang_thai_1_graph.png')
print("Graph saved as trang_thai_1_graph.png")