# Đăng nhập bằng số điện thoại Việt Nam và xử lý nguồn nội bộ trong chatbot V3

Mốc khảo sát là `994fddd4198480a17d67723603566adebb34fc93` trên `v3/thi-truong`. Chủ repo chọn phương án B, yêu cầu email khi đăng ký bằng số điện thoại.

## Mục tiêu

- Cho người dùng V3 đăng ký bằng email, số di động Việt Nam và mật khẩu. Xác minh số điện thoại qua SMS và xác minh email trong cùng lượt đăng ký trước khi tạo tài khoản.
- Cho tài khoản đã đăng ký số điện thoại đăng nhập bằng số đó và mật khẩu, và đặt lại mật khẩu bằng mã SMS.
- Chặn tên và đường dẫn tài liệu nội bộ do AI trả về trước khi dữ liệu tới trình duyệt, kể cả khi tải lại lịch sử.

## Phương án đã cân nhắc

| Phương án | Tác động | Quyết định |
| --- | --- | --- |
| A. Đăng ký chỉ bằng điện thoại | Ít trường hơn khi đăng ký. Cần thay đổi giả định bắt buộc có email trong API, quản trị và thông báo. | |
| B. Đăng ký bằng điện thoại và email bắt buộc | Thêm một phương thức đăng nhập và khôi phục trên cùng một tài khoản. Giữ email cho các chức năng hiện có. | Chủ repo đã chọn. |

Backend IPRM là nơi áp dụng chính sách xác thực. Đề xuất dùng eSMS để chuyển phát OTP và một bộ gửi giả trong kiểm thử. Với chatbot, chọn xử lý tại proxy IPRM để dữ liệu sạch ở cả API stream và API lịch sử. Có thể chuyển bằng chứng cho chủ server AI nếu nguồn phát sinh nằm ở đó.

## Luồng người dùng

- **Đăng nhập** hiển thị lựa chọn *Email* và *Số điện thoại* khi tính năng điện thoại khả dụng. Với *Số điện thoại*, người dùng nhập số và mật khẩu. Google vẫn xuất hiện theo cấu hình hiện tại.
- **Đăng ký bằng số điện thoại** thu email, số điện thoại và mật khẩu theo chính sách hiện tại. Người dùng bấm *Gửi mã xác minh*, nhập mã SMS và mã nhận qua email, rồi bấm *Tạo tài khoản*. Chỉ tạo tài khoản khi cả hai mã thuộc cùng một lượt đăng ký và còn hiệu lực. Xác minh cả hai kênh trong một lượt giúp tránh trường hợp một người đăng ký email của người khác bằng số điện thoại do họ kiểm soát, sau đó giữ quyền khôi phục qua SMS khi chủ email đặt lại mật khẩu.
- **Quên mật khẩu** cho người dùng chọn *Email* hoặc *SMS*. Với SMS, giao diện nhận số điện thoại, sau đó nhận mã, mật khẩu mới và xác nhận mật khẩu. Sau khi đổi thành công, quay về đăng nhập.
- Chấp nhận dạng nội địa `0…` và quốc tế `+84…`, cho phép dấu cách hoặc dấu gạch phân tách hợp lệ, và chuẩn hóa về `+84…` ở backend. Dùng metadata số điện thoại để xác nhận đây là số di động Việt Nam. Dạng nhập khác vùng, số bàn, số cũ sai độ dài và số sai định dạng bị báo lỗi tại ô nhập.
- Phạm vi bản đầu là tài khoản mới tạo qua luồng điện thoại. Chức năng thêm, đổi, gỡ số trên tài khoản hiện có là một luồng riêng cần chính sách xác thực lại. Nếu email đã có tài khoản, giao diện hướng người dùng về đăng nhập hoặc quên mật khẩu theo email.

## Thiết kế backend xác thực

- Thêm `phone_e164` và `phone_verified_at` cho người dùng. Hai trường cho phép null đối với tài khoản cũ. Thêm chỉ mục duy nhất cho số đã lưu và giữ ràng buộc email hiện có. Migration đi sau `0025_merge_chatbot_fx_heads`.
- Bổ sung API trong `/api/v1/auth/phone` cho yêu cầu và hoàn tất đăng ký, đăng nhập, yêu cầu và hoàn tất đặt lại mật khẩu. Phản hồi đăng nhập dùng cấu trúc session, cookie và CSRF hiện tại. Dùng kiểm tra origin và cơ chế giới hạn băm mật khẩu hiện tại cho các route phù hợp. Công bố trạng thái cấu hình các luồng điện thoại qua endpoint providers. Đăng nhập bằng số đã xác minh hoạt động độc lập với dịch vụ gửi mã. Đăng ký bằng điện thoại yêu cầu cấu hình eSMS và SMTP dành cho mã đăng ký. Khôi phục SMS chỉ cần cấu hình eSMS. Sự cố gửi mã được xử lý ở luồng gửi.
- Tái sử dụng kiểm tra mật khẩu, khóa tài khoản, audit và tạo phiên. Cả hai phương thức đăng nhập cùng sử dụng bộ đếm trên một tài khoản. Số điện thoại chỉ đăng nhập được khi đã xác minh. Email, Google, API hiện tại và các phiên hợp lệ tiếp tục hoạt động cho tài khoản từ trước migration.
- Tạo mã sáu chữ số độc lập cho từng kênh bằng bộ sinh ngẫu nhiên an toàn. Với đăng ký, gửi mã SMS và mã email riêng, và chỉ chấp nhận cặp mã của cùng lượt. Với khôi phục, gửi một mã SMS. Lưu HMAC theo ID yêu cầu, mục đích, kênh, số chuẩn hóa, và email đối với đăng ký hoặc ID tài khoản đối với khôi phục. Giá trị mặc định là hiệu lực 5 phút, chờ 60 giây giữa hai lần gửi, tối đa 5 lần nhập mỗi mã, 5 yêu cầu gửi mỗi số mỗi giờ và 20 yêu cầu mỗi IP mỗi giờ. Số lần nhập có giới hạn bổ sung theo số và IP trong cửa sổ 1 giờ để gửi lại mã không làm mới toàn bộ lượt thử. Áp dụng thêm giới hạn gửi đăng ký theo email để một địa chỉ không bị gửi nhiều mã từ các số khác nhau. Các giới hạn chạy ở backend, lưu trạng thái dùng chung trong PostgreSQL và áp dụng cho cả yêu cầu đủ điều kiện lẫn yêu cầu khôi phục không khớp tài khoản. Có cơ chế dọn bản ghi mã và bộ đếm đã hết hạn.
- Mỗi mục đích có tối đa một yêu cầu còn dùng được trên một số. Gửi lại được chấp nhận sẽ thay thế mã trước. Lần xác minh sai phải ghi nhận trước khi trả lỗi. Giao dịch hoàn tất đăng ký tiêu thụ yêu cầu và tạo tài khoản với cả hai mốc xác minh cùng lúc. Dùng SMTP mailer hiện có để gửi mã email đăng ký và áp dụng hai mã cho luồng đăng ký qua điện thoại trên mọi cấu hình. Luồng đăng ký email cũ tiếp tục tuân theo cấu hình xác minh email hiện tại. Chỉ mục duy nhất xử lý hai yêu cầu đăng ký cạnh tranh trên cùng email hoặc số.
- Khôi phục SMS chỉ áp dụng cho tài khoản người dùng đang hoạt động, có mật khẩu cục bộ và đã xác minh số. Phản hồi yêu cầu gửi mã có cùng mã trạng thái và nội dung theo một cấu trúc chung cho số hợp lệ về định dạng, độc lập với việc số đó có tài khoản đủ điều kiện. Đưa việc gọi cổng SMS ra sau khi trả phản hồi để thời gian chờ mạng của nhà cung cấp không lộ tình trạng tài khoản. Với số không đủ điều kiện, trình duyệt vẫn nhận ID yêu cầu ngẫu nhiên cùng định dạng và luồng xác nhận trả lỗi chung. Việc yêu cầu mã tự nó không khóa tài khoản. [OWASP Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html)
- Khi đặt lại thành công, trong cùng giao dịch tiêu thụ mã, đổi mật khẩu, xóa trạng thái khóa do đăng nhập sai, vô hiệu hóa các mã và liên kết khôi phục khác cho tài khoản, và thu hồi tất cả phiên. Giao dịch đổi mật khẩu hoặc đặt lại qua email cũng vô hiệu hóa mã khôi phục SMS đang mở, kể cả các route tương thích dùng chung trong API xác thực. Duy trì thứ tự khóa hàng người dùng trước hàng mã khôi phục khi cùng thao tác trên hai loại dữ liệu. Chứng minh quyền sử dụng số điện thoại không xác minh email.
- Cổng eSMS nhận số và mẫu tin nhắn đúng mục đích qua API HTTPS từ backend. Cấu hình nhà cung cấp, thông tin xác thực và mẫu tin nằm phía server. Trạng thái nhà cung cấp tiếp nhận yêu cầu khác với việc điện thoại đã nhận SMS. Khi có từ chối dứt khoát, vô hiệu mã tương ứng. Khi timeout chưa rõ kết quả, giữ mã trong thời hạn nếu người dùng đã nhận được, và để người dùng chủ động gửi lại sau thời gian chờ. Dùng ID gửi ổn định theo yêu cầu và tránh tự gửi trùng. Bản đầu gửi ở tác vụ nền trong tiến trình API. Nếu tiến trình dừng trước khi gửi, người dùng yêu cầu mã mới khi hết thời gian chờ. Phản hồi tiếp nhận của IPRM không phải xác nhận đã gửi. OTP và số đầy đủ không xuất hiện trong log, audit, nội dung phản hồi API hay thông báo lỗi gửi về trình duyệt. [eSMS API dành cho nhà phát triển](https://samplefordevelopers.esms.vn/)
- Các luồng gửi được bật qua cấu hình tương ứng khi cổng gửi sẵn sàng. Bộ gửi giả chỉ dùng trong test hoặc môi trường phát triển được cấu hình rõ ràng. Việc nghiệm thu SMS thật cần tài khoản eSMS, cấu hình gửi OTP đã được cấp và một số kiểm thử được phép nhận tin. Chạy toàn bộ kiểm thử tự động với bộ gửi giả khi chưa có cấu hình này.

## Thiết kế backend chatbot

Backend hiện chuyển nguyên phần lớn khung SSE từ upstream. Giao diện dùng `meta.sources` để hiện danh sách nguồn. API lịch sử cũng chuyển nguyên văn `content` của từng tin nhắn. Bắt đầu bằng fixture dựa trên payload mẫu nếu có, hoặc cách upstream được tích hợp hiện tại, để phân biệt nhãn nguồn với tham chiếu nằm trong câu trả lời.

- **Nguồn và metadata**. Chỉ chuyển những trường thuộc giao thức được frontend dùng. Bỏ tên và đường dẫn tài liệu nội bộ khỏi `meta.sources`, gồm tên file, đường dẫn tương đối, đường dẫn Windows/POSIX và URL nội bộ đã xác định. Giữ link nguồn công khai hợp lệ và cơ chế kiểm tra `suggested_action` hiện tại.
- **Câu trả lời**. Dùng cùng chính sách lọc tham chiếu nội bộ cho `delta`, `replace` và nội dung assistant từ history. Nếu assistant trả tên `.md` đứng riêng mà không có URL công khai đi kèm, ẩn tên đó. Giữ URL Markdown công khai hợp lệ và tên file trong ngữ cảnh mã nguồn hợp lệ khi không mang đường dẫn hay dấu hiệu tài liệu nội bộ. Với `delta`, giữ lại phần đuôi chưa phân loại theo giới hạn kích thước để nhận diện tham chiếu bị chia giữa nhiều sự kiện SSE. Xả phần văn bản an toàn đúng lúc trước `done` hoặc khi stream kết thúc, và đặt lại phần đuôi khi có `replace`. Văn bản bình thường vẫn đến dần. Giữ nội dung người dùng trong lịch sử, Markdown thông thường, link công khai và giao thức mã Pine hợp lệ. Phạm vi lọc nội dung là tham chiếu file nội bộ theo dạng xác định được, gồm tham chiếu dạng nguồn/chú thích và đường dẫn nội bộ.
- **Lỗi và tương thích**. Giữ hợp đồng `delta`, `replace`, `meta`, `error`, `done`. Dùng thông báo lỗi phía IPRM cho lỗi upstream chứa chi tiết nội bộ. Xác nhận ngăn kéo Trợ lý và luồng dùng chung với Pine Copilot vẫn nhận câu trả lời và hành động hợp lệ.

## Kiểm tra để nghiệm thu

- PostgreSQL migration từ schema đang chạy, dữ liệu tài khoản cũ, và chặn trùng giữa `0…` với `+84…`.
- Đăng ký với cả hai mã cùng lượt, từ chối mã chéo lượt hoặc sai kênh, đăng nhập bằng số và email, hồi quy Google, khóa đăng nhập, cookie/CSRF, và UI khi cổng gửi tắt.
- Mã sai, hết hạn, đã dùng, gửi lại, giới hạn theo số/IP và yêu cầu đồng thời. Kiểm tra phản hồi trung tính khi quên mật khẩu, thu hồi phiên và vô hiệu các mã/đường dẫn khôi phục cũ, phân biệt xác minh số với xác minh email, và lỗi cổng gửi, đăng nhập bằng số khi cổng gửi tắt, và trạng thái có thể gửi lại sau gián đoạn tác vụ nền.
- Chat fixture có nguồn nội bộ trong metadata, tên `.md` đứng riêng hoặc đường dẫn trong câu trả lời, tham chiếu bị chia qua nhiều delta, replace, history và lỗi upstream. Kiểm tra nguyên văn câu trả lời thường, link công khai, thứ tự sự kiện, nội dung người dùng và hành động Pine.
- Sau kiểm thử tự động, kiểm tra UI V3 trong môi trường cô lập. Kiểm tra SMS đến thiết bị thật khi có cấu hình và số thử. Đối chiếu chatbot bằng một phản hồi từ server AI của nhóm khi có quyền truy cập môi trường thử.
