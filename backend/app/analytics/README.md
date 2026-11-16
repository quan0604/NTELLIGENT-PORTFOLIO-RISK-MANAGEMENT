# Vị trí triển khai các module phân tích

TV3 triển khai kế toán, định giá, hiệu suất và rủi ro tại thư mục này theo [hướng dẫn bắt đầu](../../../Ke_hoach_phan_cong/07_Bat_dau_TV3.md). TV2 tích hợp qua đầu vào/đầu ra đã thống nhất. Module tính toán nhận dữ liệu từ tham số để TV3 kiểm thử độc lập với FastAPI và cơ sở dữ liệu. Adapter lấy giá qua mạng được đặt tách khỏi module tính toán.

Dùng [bộ dữ liệu thử kế toán](../../tests/fixtures/accounting_basic.json) để đối chiếu giá vốn, số dư và lãi lỗ khi bắt đầu T03 và T09.
