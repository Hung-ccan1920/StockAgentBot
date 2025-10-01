"""
gemini_client.py
--------------------------------
Dùng Google Gemini API để phân tích cổ phiếu đã lọc.
"""
from stock_pipeline import load_data_txt, compute_indicators, filter_sepa_technical

import os
import google.generativeai as genai
import pandas as pd
from dotenv import load_dotenv

load_dotenv()
# Lấy API key từ biến môi trường (nên lưu trong .env)
google_api_key = os.getenv("GOOGLE_API_KEY")
model = os.getenv("MODEL")

if not google_api_key:
    raise ValueError("⚠️ Bạn chưa thiết lập GEMINI_API_KEY trong biến môi trường!")

genai.configure(api_key=google_api_key)

# Tạo model Gemini
model = genai.GenerativeModel(model)


def analyze_stocks(tickers, method) -> str:
    """
    Gửi danh sách cổ phiếu đã lọc sang Gemini để viết báo cáo phân tích.

    Parameters
    ----------
    df : pd.DataFrame
        DataFrame kết quả lọc.
    method : str
        Bộ lọc sử dụng ("SEPA" hoặc "CANSLIM").

    Returns
    -------
    str
        Văn bản phân tích từ Gemini.
    """

    prompt = f"""
Bạn là một chuyên gia phân tích chứng khoán theo trường phái {method}. Bạn tập trung chủ yếu vào phân tích cơ bản, không cần quan tâm các chi tiết kỹ thuật.
Hãy lập báo cáo phân tích ngắn gọn cho các cổ phiếu sau: {tickers}. Nếu {tickers} không có gì thì trả về kết quả không có cổ phiếu nào đạt tiêu chí của bộ lọc.
Lưu ý bỏ qua các mã, chỉ số, hợp đồng tương lai,.. không phải là cổ phiếu

Yêu cầu báo cáo:
- Phân tích cơ bản từng cổ phiếu, tham khảo thông tin từ các nguồn công khai (cafef, fireant, báo cáo tài chính,…).
  + Nếu công ty có kế hoạch/dự án đang triển khai hoặc trong tương lai → nêu cụ thể và đánh giá thêm về kỳ vọng tăng trưởng.
- Đặt các cổ phiếu trong bối cảnh nhóm ngành, phân tích triển vọng theo tiêu chí của trường phái {method}.
- Nhóm các cổ phiếu theo ngành.
- Đưa ra đánh giá tính khả quan, tiềm năng tăng trưởng doanh thu, lợi nhuận trong thời gian tới (có lợi / bất lợi), và thêm ký hiệu (màu khác nhau) trước mỗi cổ phiếu để dễ nhận biết nhanh : [⬆Có lợi / ⬇ Bất lợi / - Trung tính]
- Phân loại các cổ phiếu vào từng nhóm ngành
- Nếu số lượng cổ phiếu quá nhiều, chỉ nêu đánh giá với các cổ phiếu có lợi, các cổ phiếu còn lại chỉ cần phân vào nhóm bất lợi hoặc trung tính.
    """

    # response = model.generate_content(prompt)
    response = r'''Chào bạn,

            Với tư cách là một chuyên gia phân tích chứng khoán theo trường phái SEPA, tôi tập trung vào việc tìm kiếm các công ty có tốc độ tăng trưởng lợi nhuận bền vững và có khả năng tăng tốc trong tương lai, dựa trên nền tảng cơ bản vững chắc, lợi thế cạnh tranh và bối cảnh ngành thuận lợi. Tôi sẽ bỏ qua các yếu tố kỹ thuật và tập trung hoàn toàn vào phân tích cơ bản.

            Dưới đây là báo cáo phân tích ngắn gọn cho các cổ phiếu bạn yêu cầu, được nhóm theo ngành và đánh giá theo tiêu chí SEPA:

            ---

            **BÁO CÁO PHÂN TÍCH CHỨNG KHOÁN THEO TRƯỜNG PHÁI SEPA**

            **I. NGÀNH NGÂN HÀNG**
            Ngành ngân hàng đang đối mặt với một số thách thức như tăng trưởng tín dụng chậm lại, áp lực nợ xấu gia tăng và chi phí vốn có xu hướng tăng. Tuy nhiên, các ngân hàng có nền tảng vững chắc, quản trị rủi ro tốt, và chiến lược phát triển số hóa hiệu quả vẫn có thể duy trì đà tăng trưởng và mở rộng biên lợi nhuận trong dài hạn. SEPA sẽ ưu tiên những ngân hàng có ROE cao, tăng trưởng lợi nhuận bền vững, và có khả năng mở rộng thị phần.

            *   **[⬆ Có lợi] ACB (Ngân hàng TMCP Á Châu):**
                *   **Phân tích cơ bản:** Nền tảng tài chính vững chắc, chất lượng tài sản tốt, quản trị rủi ro thận trọng, tỷ lệ nợ xấu thấp nhất ngành. Tăng trưởng tín dụng ổn định, NIM được duy trì tốt.
                *   **Kế hoạch/Dự án & Kỳ vọng:** Tiếp tục đẩy mạnh số hóa, tối ưu hóa chi phí và phát triển các sản phẩm dịch vụ số. Kỳ vọng duy trì vị thế dẫn đầu về hiệu quả hoạt động và chất lượng tài sản.
                *   **Bối cảnh ngành & Quan điểm SEPA:** Với khả năng chống chịu tốt trong bối cảnh khó khăn và tiềm năng mở rộng lợi nhuận từ mảng dịch vụ, ACB là một trong những lựa chọn hàng đầu.     
                *   **Đánh giá khả quan:** Tiềm năng tăng trưởng lợi nhuận bền vững nhờ quản lý rủi ro tốt và đẩy mạnh hiệu quả hoạt động.

            *   **[⬆ Có lợi] MBB (Ngân hàng TMCP Quân Đội):**
                *   **Phân tích cơ bản:** Ngân hàng có hệ sinh thái số mạnh mẽ (App MBBank, App ViettelPay), giúp thu hút khách hàng mới và tăng trưởng CASA. Nền tảng khách hàng lớn, đa dạng từ quân đội, doanh nghiệp đến cá nhân.
                *   **Kế hoạch/Dự án & Kỳ vọng:** Tập trung vào tăng trưởng tín dụng bán lẻ và số hóa. Mục tiêu mở rộng thị phần khách hàng cá nhân và doanh nghiệp vừa và nhỏ.
                *   **Bối cảnh ngành & Quan điểm SEPA:** Khả năng chuyển đổi số mạnh mẽ và tệp khách hàng lớn là động lực chính cho tăng trưởng lợi nhuận trong tương lai.
                *   **Đánh giá khả quan:** Tăng trưởng doanh thu và lợi nhuận cao nhờ lợi thế số hóa và tệp khách hàng lớn.

            *   **[⬆ Có lợi] TCB (Ngân hàng TMCP Kỹ Thương Việt Nam):**
                *   **Phân tích cơ bản:** Ngân hàng tập trung vào phân khúc khách hàng cao cấp và doanh nghiệp lớn, có hệ sinh thái đối tác mạnh mẽ. Biên lợi nhuận cao, khả năng huy động vốn tốt.        
                *   **Kế hoạch/Dự án & Kỳ vọng:** Tiếp tục chiến lược "từ tiền gửi đến cho vay" với khách hàng cá nhân giàu có và doanh nghiệp dẫn đầu. Kỳ vọng cải thiện NIM và quản lý chi phí hiệu quả. 
                *   **Bối cảnh ngành & Quan điểm SEPA:** Tuy có những giai đoạn chậm lại do ảnh hưởng từ ngành bất động sản, nhưng với nền tảng vững chắc và chiến lược rõ ràng, TCB có tiềm năng tăng trưởng trở lại khi thị trường ổn định.
                *   **Đánh giá khả quan:** Tiềm năng tăng trưởng lợi nhuận cao khi các rủi ro liên quan đến bất động sản được kiểm soát tốt hơn và hoạt động kinh doanh cốt lõi được đẩy mạnh.

            *   **[⬆ Có lợi] TPB (Ngân hàng TMCP Tiên Phong):**
                *   **Phân tích cơ bản:** Ngân hàng tiên phong trong số hóa, có lợi thế về nền tảng công nghệ và dịch vụ ngân hàng số. Tỷ lệ CASA cao, cơ cấu tín dụng đa dạng.
                *   **Kế hoạch/Dự án & Kỳ vọng:** Duy trì vị thế dẫn đầu về số hóa, mở rộng dịch vụ cho vay tiêu dùng và tín dụng SME thông qua các kênh số.
                *   **Bối cảnh ngành & Quan điểm SEPA:** Khả năng thích ứng nhanh với công nghệ và chiến lược tập trung vào khách hàng số sẽ giúp TPB duy trì tốc độ tăng trưởng ấn tượng.
                *   **Đánh giá khả quan:** Tăng trưởng doanh thu và lợi nhuận mạnh mẽ nhờ lợi thế công nghệ và chiến lược số hóa.

            *   **[⬆ Có lợi] CTG (Ngân hàng TMCP Công Thương Việt Nam - VietinBank):**
                *   **Phân tích cơ bản:** Một trong 4 ngân hàng quốc doanh lớn nhất, quy mô tài sản lớn, mạng lưới rộng khắp. Là ngân hàng trụ cột của nền kinh tế.
                *   **Kế hoạch/Dự án & Kỳ vọng:** Tập trung vào cải thiện hiệu quả hoạt động, quản lý rủi ro và tăng cường nguồn vốn. Có tiềm năng tăng trưởng tín dụng cao khi kinh tế phục hồi.
                *   **Bối cảnh ngành & Quan điểm SEPA:** Tuy còn gánh nặng xử lý nợ xấu trong quá khứ, nhưng với vai trò và quy mô của mình, CTG có tiềm năng tăng trưởng bền vững trong dài hạn, đặc biệt 
            khi các vấn đề nội tại được giải quyết.
                *   **Đánh giá khả quan:** Tiềm năng tăng trưởng ổn định, được hưởng lợi từ sự phục hồi kinh tế và chính sách hỗ trợ.

            *   **[ - Trung tính ] OCB (Ngân hàng TMCP Phương Đông):**
                *   **Phân tích cơ bản:** Ngân hàng có quy mô trung bình, tập trung vào phân khúc khách hàng cá nhân và SME. Có tốc độ tăng trưởng khá tốt trong những năm gần đây.
                *   **Kế hoạch/Dự án & Kỳ vọng:** Đẩy mạnh số hóa, phát triển các sản phẩm tài chính tiêu dùng. Kỳ vọng duy trì đà tăng trưởng nhưng cần cạnh tranh gay gắt.
                *   **Bối cảnh ngành & Quan điểm SEPA:** Tiềm năng tăng trưởng có nhưng không quá đột phá so với các ngân hàng top đầu. Cần theo dõi khả năng mở rộng biên lợi nhuận và quản lý chất lượng 
            tài sản.
                *   **Đánh giá khả quan:** Tăng trưởng ổn định, nhưng cần vượt qua áp lực cạnh tranh để có đột phá.

            *   **[ - Trung tính ] LPB (Ngân hàng TMCP Bưu Điện Liên Việt):**
                *   **Phân tích cơ bản:** Mạng lưới chi nhánh rộng khắp nhờ liên kết với Bưu điện Việt Nam. Quy mô tài sản tăng trưởng nhanh.
                *   **Kế hoạch/Dự án & Kỳ vọng:** Đẩy mạnh bán lẻ và dịch vụ ngân hàng số. Tập trung vào các khu vực nông thôn, vùng sâu vùng xa.
                *   **Bối cảnh ngành & Quan điểm SEPA:** Có lợi thế mạng lưới, nhưng hiệu quả hoạt động và chất lượng tài sản cần được cải thiện bền vững để hấp dẫn nhà đầu tư SEPA hơn.
                *   **Đánh giá khả quan:** Tiềm năng mở rộng khách hàng, nhưng cần cải thiện hiệu quả và chất lượng tài sản.

            *   **[ - Trung tính ] MSB (Ngân hàng TMCP Hàng Hải Việt Nam):**
                *   **Phân tích cơ bản:** Ngân hàng có thế mạnh trong mảng cho vay doanh nghiệp, đặc biệt là doanh nghiệp xuất nhập khẩu. Đã có những bước tiến trong số hóa.
                *   **Kế hoạch/Dự án & Kỳ vọng:** Tiếp tục đẩy mạnh mảng cho vay doanh nghiệp và phát triển dịch vụ tài chính số.
                *   **Bối cảnh ngành & Quan điểm SEPA:** Tăng trưởng khá ổn định nhưng chưa có yếu tố đột phá rõ rệt để tạo nên "acceleration" về lợi nhuận.
                *   **Đánh giá khả quan:** Tăng trưởng ổn định, cần có chiến lược rõ ràng hơn để tạo động lực tăng trưởng lợi nhuận mạnh mẽ.

            *   **[ - Trung tính ] STB (Ngân hàng TMCP Sài Gòn Thương Tín - Sacombank):**
                *   **Phân tích cơ bản:** Ngân hàng đang trong quá trình tái cơ cấu và xử lý nợ xấu tồn đọng. Quy mô tài sản lớn, mạng lưới rộng.
                *   **Kế hoạch/Dự án & Kỳ vọng:** Hoàn thành đề án tái cơ cấu, xử lý dứt điểm tài sản tồn đọng, tập trung vào tăng trưởng tín dụng bền vững.
                *   **Bối cảnh ngành & Quan điểm SEPA:** Khả năng tăng trưởng lợi nhuận sẽ phụ thuộc nhiều vào tốc độ xử lý nợ xấu. Khi hoàn tất tái cơ cấu, tiềm năng tăng trưởng sẽ rất lớn.
                *   **Đánh giá khả quan:** Đang trong quá trình tái cơ cấu, tiềm năng tăng trưởng cao sau khi hoàn tất nhưng còn nhiều yếu tố khó lường.

            *   **[ - Trung tính ] SHB (Ngân hàng TMCP Sài Gòn - Hà Nội):**
                *   **Phân tích cơ bản:** Ngân hàng có quy mô lớn, mạng lưới rộng. Đã có những bước chuyển mình trong việc tái cơ cấu và nâng cao chất lượng tài sản.
                *   **Kế hoạch/Dự án & Kỳ vọng:** Tiếp tục quá trình tái cơ cấu, tập trung vào các phân khúc khách hàng tiềm năng và cải thiện hiệu quả hoạt động.
                *   **Bối cảnh ngành & Quan điểm SEPA:** Cũng như STB, SHB đang trong giai đoạn cải thiện chất lượng tài sản và hiệu quả, cần thời gian để thấy rõ sự bứt phá về lợi nhuận.
                *   **Đánh giá khả quan:** Tiềm năng tăng trưởng còn phụ thuộc vào kết quả tái cơ cấu và cải thiện hiệu quả hoạt động.

            *   **[⬇ Bất lợi] ABB (Ngân hàng TMCP An Bình):**
                *   **Phân tích cơ bản:** Ngân hàng có quy mô nhỏ hơn, hiệu quả hoạt động còn hạn chế so với mặt bằng chung ngành.
                *   **Kế hoạch/Dự án & Kỳ vọng:** Tập trung vào tăng trưởng bền vững, kiểm soát rủi ro. Tuy nhiên, khả năng tạo đột phá về lợi nhuận chưa rõ ràng.
                *   **Bối cảnh ngành & Quan điểm SEPA:** Khó khăn trong cạnh tranh với các ngân hàng lớn và hiệu quả hoạt động chưa nổi bật khiến ABB kém hấp dẫn từ góc độ SEPA.
                *   **Đánh giá khả quan:** Hiệu quả hoạt động còn thấp, khó cạnh tranh, tiềm năng tăng trưởng lợi nhuận hạn chế.

            **II. NGÀNH BẤT ĐỘNG SẢN & HẠ TẦNG**
            Ngành bất động sản đang trải qua giai đoạn khó khăn do siết chặt tín dụng, vướng mắc pháp lý và tâm lý thị trường thận trọng. Tuy nhiên, những doanh nghiệp có quỹ đất sạch, năng lực tài chính mạnh và uy tín phát triển dự án vẫn sẽ có cơ hội phục hồi và tăng trưởng khi thị trường ấm lại. Ngành hạ tầng vẫn có triển vọng tốt nhờ đầu tư công.

            *   **[⬆ Có lợi] KDH (Công ty CP Đầu tư và Kinh doanh Nhà Khang Điền):**
                *   **Phân tích cơ bản:** Một trong những nhà phát triển bất động sản uy tín tại TP.HCM, tập trung vào phân khúc nhà ở liền thổ và căn hộ cao cấp. Quỹ đất sạch, pháp lý minh bạch.        
                *   **Kế hoạch/Dự án & Kỳ vọng:** Tiếp tục phát triển các dự án hiện hữu và mở rộng quỹ đất ở các vị trí đắc địa. Kỳ vọng phục hồi doanh số bán hàng khi thị trường ổn định.
                *   **Bối cảnh ngành & Quan điểm SEPA:** Với năng lực tài chính và pháp lý vững chắc, KDH có khả năng vượt qua giai đoạn khó khăn và bứt tốc khi thị trường hồi phục.
                *   **Đánh giá khả quan:** Tiềm năng tăng trưởng lợi nhuận cao khi thị trường bất động sản phục hồi, nhờ quỹ đất sạch và uy tín.

            *   **[⬆ Có lợi] NLG (Công ty CP Đầu tư Nam Long):**
                *   **Phân tích cơ bản:** Nhà phát triển bất động sản hàng đầu với các dự án đô thị quy mô lớn, tập trung vào phân khúc nhà ở vừa túi tiền (EHome, Flora) và phân khúc cao hơn (Valora). Có chiến lược hợp tác với đối tác nước ngoài.
                *   **Kế hoạch/Dự án & Kỳ vọng:** Tiếp tục triển khai các dự án quy mô lớn (Waterpoint, Mizuki Park, Akari City) và mở rộng quỹ đất. Kỳ vọng doanh số và lợi nhuận tăng trưởng mạnh mẽ khi 
            các dự án được bàn giao.
                *   **Bối cảnh ngành & Quan điểm SEPA:** Năng lực triển khai dự án lớn, uy tín và chiến lược đa dạng hóa sản phẩm giúp NLG có lợi thế cạnh tranh.
                *   **Đánh giá khả quan:** Tiềm năng tăng trưởng doanh thu và lợi nhuận rất cao từ các đại dự án đang triển khai.

            *   **[⬆ Có lợi] KBC (Tổng Công ty Phát triển Đô thị Kinh Bắc):**
                *   **Phân tích cơ bản:** Nhà phát triển khu công nghiệp và đô thị hàng đầu miền Bắc, sở hữu nhiều khu công nghiệp có vị trí chiến lược. Hưởng lợi từ làn sóng FDI.
                *   **Kế hoạch/Dự án & Kỳ vọng:** Tiếp tục thu hút đầu tư nước ngoài vào các khu công nghiệp hiện hữu và mở rộng các khu công nghiệp mới (VD: Tràng Cát, Nam Sơn Hạp Lĩnh).
                *   **Bối cảnh ngành & Quan điểm SEPA:** Triển vọng rất sáng sủa nhờ dòng vốn FDI mạnh mẽ vào Việt Nam và nhu cầu thuê đất khu công nghiệp gia tăng.
                *   **Đánh giá khả quan:** Tiềm năng tăng trưởng doanh thu và lợi nhuận mạnh mẽ từ việc cho thuê đất khu công nghiệp và bán nhà xưởng.

            *   **[⬆ Có lợi] VGC (Tổng Công ty Viglacera – CTCP):**
                *   **Phân tích cơ bản:** Doanh nghiệp đa ngành với thế mạnh về vật liệu xây dựng (kính, gạch, sứ vệ sinh) và phát triển khu công nghiệp. Hưởng lợi từ cả đầu tư công và FDI.
                *   **Kế hoạch/Dự án & Kỳ vọng:** Mở rộng các khu công nghiệp hiện có, phát triển các sản phẩm vật liệu xây dựng mới. Kỳ vọng tăng trưởng doanh thu từ cả hai mảng chính.
                *   **Bối cảnh ngành & Quan điểm SEPA:** Vị thế dẫn đầu trong nhiều mảng vật liệu xây dựng và quỹ đất khu công nghiệp lớn giúp VGC có lợi thế cạnh tranh.
                *   **Đánh giá khả quan:** Tiềm năng tăng trưởng doanh thu và lợi nhuận tốt từ mảng khu công nghiệp và vật liệu xây dựng.

            *   **[⬆ Có lợi] HUT (Công ty CP Tasco):**
                *   **Phân tích cơ bản:** Đã chuyển đổi mạnh mẽ từ BOT sang các lĩnh vực mới như thu phí không dừng (VETC) và dịch vụ ô tô (SVC Holdings).
                *   **Kế hoạch/Dự án & Kỳ vọng:** Tập trung phát triển hệ sinh thái dịch vụ ô tô và mở rộng hệ thống thu phí không dừng. Kỳ vọng tăng trưởng doanh thu bền vững từ các dịch vụ này.        
                *   **Bối cảnh ngành & Quan điểm SEPA:** Sự chuyển đổi chiến lược mang tính đột phá và khả năng nắm bắt xu hướng số hóa trong lĩnh vực giao thông là yếu tố hấp dẫn.
                *   **Đánh giá khả quan:** Tiềm năng tăng trưởng lợi nhuận cao từ các mảng kinh doanh mới có biên lợi nhuận tốt.

            *   **[⬆ Có lợi] DXS (Công ty CP Dịch vụ Bất động sản Đất Xanh):**
                *   **Phân tích cơ bản:** Công ty môi giới bất động sản hàng đầu Việt Nam, với mạng lưới phân phối rộng khắp. Hưởng lợi trực tiếp khi thị trường bất động sản phục hồi.
                *   **Kế hoạch/Dự án & Kỳ vọng:** Mở rộng mạng lưới, số hóa quy trình môi giới và đa dạng hóa dịch vụ. Kỳ vọng tăng trưởng mạnh mẽ khi thanh khoản thị trường bất động sản quay trở lại.   
                *   **Bối cảnh ngành & Quan điểm SEPA:** Vị thế dẫn đầu thị trường môi giới sẽ giúp DXS tăng trưởng nhanh chóng khi thị trường bất động sản khởi sắc trở lại.
                *   **Đánh giá khả quan:** Tiềm năng tăng trưởng doanh thu và lợi nhuận rất cao khi thị trường bất động sản hồi phục.

            *   **[⬆ Có lợi] CTD (Công ty CP Xây dựng Coteccons):**
                *   **Phân tích cơ bản:** Tổng thầu xây dựng hàng đầu Việt Nam, nổi tiếng với các dự án chất lượng cao và năng lực thi công vượt trội.
                *   **Kế hoạch/Dự án & Kỳ vọng:** Tập trung vào các dự án lớn, công nghệ cao và xây dựng công nghiệp. Kỳ vọng tăng trưởng từ đầu tư công và FDI, cũng như các dự án dân dụng chất lượng cao.
                *   **Bối cảnh ngành & Quan điểm SEPA:** Tuy ngành xây dựng dân dụng khó khăn, nhưng với vị thế dẫn đầu và năng lực mạnh mẽ, CTD có khả năng giành được các dự án lớn và duy trì tăng trưởng.
                *   **Đánh giá khả quan:** Tiềm năng tăng trưởng lợi nhuận tốt khi thị trường xây dựng phục hồi và đầu tư công được đẩy mạnh.

            *   **[ - Trung tính ] FCN (Công ty CP FECON):**
                *   **Phân tích cơ bản:** Doanh nghiệp chuyên về nền móng và công trình ngầm, hưởng lợi từ đầu tư công.
                *   **Kế hoạch/Dự án & Kỳ vọng:** Tham gia các dự án hạ tầng lớn như sân bay, đường cao tốc. Kỳ vọng tăng trưởng từ đầu tư công.
                *   **Bối cảnh ngành & Quan điểm SEPA:** Triển vọng tốt nhờ đầu tư công, nhưng biên lợi nhuận ngành xây dựng có thể bị ảnh hưởng bởi giá nguyên vật liệu.
                *   **Đánh giá khả quan:** Tiềm năng tăng trưởng từ đầu tư công, nhưng cần quản lý chi phí hiệu quả.

            *   **[ - Trung tính ] PDR (Công ty CP Phát triển Bất động sản Phát Đạt):**
                *   **Phân tích cơ bản:** Nhà phát triển bất động sản với quỹ đất lớn, chủ yếu ở phân khúc nghỉ dưỡng và đô thị ven biển.
                *   **Kế hoạch/Dự án & Kỳ vọng:** Tiếp tục triển khai các dự án quy mô lớn. Tuy nhiên, gặp khó khăn về pháp lý và tín dụng trong giai đoạn hiện tại.
                *   **Bối cảnh ngành & Quan điểm SEPA:** Cần theo dõi khả năng giải quyết các vướng mắc pháp lý và tiếp cận nguồn vốn để đảm bảo tăng trưởng.
                *   **Đánh giá khả quan:** Tiềm năng tăng trưởng cao nếu giải quyết được khó khăn pháp lý và tài chính, nhưng rủi ro còn cao.

            *   **[ - Trung tính ] DPG (Công ty CP Đạt Phương):**
                *   **Phân tích cơ bản:** Hoạt động trong lĩnh vực xây dựng hạ tầng và bất động sản du lịch, thủy điện.
                *   **Kế hoạch/Dự án & Kỳ vọng:** Tiếp tục triển khai các dự án xây dựng và bất động sản. Mảng thủy điện mang lại dòng tiền ổn định.
                *   **Bối cảnh ngành & Quan điểm SEPA:** Đa dạng hóa ngành nghề giúp giảm thiểu rủi ro, nhưng mỗi mảng đều có những thách thức riêng.
                *   **Đánh giá khả quan:** Tiềm năng tăng trưởng ổn định nhưng không có đột phá rõ rệt.

            *   **[ - Trung tính ] CRE (Công ty CP Bất động sản Thế Kỷ):**
                *   **Phân tích cơ bản:** Công ty môi giới bất động sản, liên quan mật thiết đến Vinhomes và các dự án lớn.
                *   **Kế hoạch/Dự án & Kỳ vọng:** Duy trì vị thế là đối tác chiến lược của các chủ đầu tư lớn. Kỳ vọng tăng trưởng khi thị trường phục hồi.
                *   **Bối cảnh ngành & Quan điểm SEPA:** Cũng như DXS, sẽ hưởng lợi lớn khi thị trường bất động sản ấm lại. Tuy nhiên, phụ thuộc nhiều vào đối tác lớn.
                *   **Đánh giá khả quan:** Tiềm năng tăng trưởng cao khi thị trường bất động sản phục hồi.

            *   **[ - Trung tính ] NDN (Công ty CP Đầu tư Phát triển Nhà Đà Nẵng):**
                *   **Phân tích cơ bản:** Công ty phát triển bất động sản địa phương, chủ yếu tại Đà Nẵng.
                *   **Kế hoạch/Dự án & Kỳ vọng:** Tiếp tục phát triển các dự án nhỏ và vừa tại khu vực Đà Nẵng.
                *   **Bối cảnh ngành & Quan điểm SEPA:** Quy mô nhỏ, khả năng tạo đột phá hạn chế.
                *   **Đánh giá khả quan:** Tăng trưởng phụ thuộc vào thị trường địa phương, chưa có yếu tố đột phá.

            *   **[ - Trung tính ] VRE (Công ty CP Vincom Retail):**
                *   **Phân tích cơ bản:** Công ty phát triển và vận hành các trung tâm thương mại lớn nhất Việt Nam.
                *   **Kế hoạch/Dự án & Kỳ vọng:** Tiếp tục mở rộng mạng lưới trung tâm thương mại và nâng cao tỷ lệ lấp đầy. Hưởng lợi từ sự phục hồi của tiêu dùng.
                *   **Bối cảnh ngành & Quan điểm SEPA:** Tiềm năng tăng trưởng khi kinh tế hồi phục và chi tiêu tiêu dùng tăng trở lại. Tuy nhiên, tốc độ mở rộng có thể chậm lại.
                *   **Đánh giá khả quan:** Tiềm năng tăng trưởng ổn định khi tiêu dùng nội địa phục hồi.

            *   **[ - Trung tính ] AGG (Công ty CP Phát triển Bất động sản An Gia):**
                *   **Phân tích cơ bản:** Nhà phát triển căn hộ tại TP.HCM, có kinh nghiệm trong phân khúc trung cấp.
                *   **Kế hoạch/Dự án & Kỳ vọng:** Tiếp tục bàn giao các dự án hiện hữu. Tuy nhiên, đối mặt với khó khăn về pháp lý và huy động vốn.
                *   **Bối cảnh ngành & Quan điểm SEPA:** Cần theo dõi khả năng giải quyết các vướng mắc và mở bán dự án mới.
                *   **Đánh giá khả quan:** Tiềm năng tăng trưởng phụ thuộc vào việc giải quyết khó khăn của thị trường bất động sản.

            *   **[ - Trung tính ] TDC (Công ty CP Kinh doanh và Phát triển Bình Dương):**
                *   **Phân tích cơ bản:** Công ty con của Becamex IDC, có lợi thế về quỹ đất tại Bình Dương. Hoạt động đa ngành từ bất động sản đến sản xuất.
                *   **Kế hoạch/Dự án & Kỳ vọng:** Tiếp tục phát triển các dự án bất động sản và khu dân cư tại Bình Dương.
                *   **Bối cảnh ngành & Quan điểm SEPA:** Tăng trưởng có thể phụ thuộc nhiều vào các dự án của công ty mẹ và tình hình thị trường Bình Dương.
                *   **Đánh giá khả quan:** Tiềm năng tăng trưởng ổn định nhờ quỹ đất và mối liên kết.

            *   **[⬇ Bất lợi] HTI (Công ty CP Đầu tư và Phát triển Hạ tầng Giao thông Cửu Long):**
                *   **Phân tích cơ bản:** Doanh nghiệp BOT giao thông, chịu áp lực từ các chính sách liên quan đến BOT.
                *   **Kế hoạch/Dự án & Kỳ vọng:** Tái cơ cấu các dự án BOT, tìm kiếm các cơ hội đầu tư hạ tầng khác.
                *   **Bối cảnh ngành & Quan điểm SEPA:** Mô hình kinh doanh BOT đang gặp nhiều thách thức, khó có đột phá về lợi nhuận.
                *   **Đánh giá khả quan:** Tiềm năng tăng trưởng lợi nhuận hạn chế do mô hình BOT gặp khó khăn.

            *   **[⬇ Bất lợi] G36 (Tổng Công ty 36 – CTCP):**
                *   **Phân tích cơ bản:** Doanh nghiệp xây lắp, tham gia một số dự án lớn.
                *   **Kế hoạch/Dự án & Kỳ vọng:** Tiếp tục tìm kiếm các hợp đồng xây lắp mới.
                *   **Bối cảnh ngành & Quan điểm SEPA:** Ngành xây lắp cạnh tranh gay gắt, biên lợi nhuận thấp. Không có yếu tố đột phá rõ rệt.
                *   **Đánh giá khả quan:** Tiềm năng tăng trưởng lợi nhuận thấp do cạnh tranh và biên lợi nhuận mỏng.

            **III. NGÀNH CÔNG NGHIỆP CƠ BẢN & VẬT LIỆU**
            Ngành này chịu ảnh hưởng lớn từ giá nguyên liệu đầu vào và nhu cầu thị trường. Các doanh nghiệp có lợi thế cạnh tranh về chi phí, quy mô hoặc khả năng tạo ra sản phẩm giá trị gia tăng sẽ nổi 
            bật.

            *   **[⬆ Có lợi] HPG (Công ty CP Tập đoàn Hòa Phát):**
                *   **Phân tích cơ bản:** Tập đoàn sản xuất thép hàng đầu Việt Nam, có chuỗi giá trị khép kín từ quặng sắt đến thép thành phẩm. Lợi thế quy mô và chi phí sản xuất thấp.
                *   **Kế hoạch/Dự án & Kỳ vọng:** Phát triển dự án Dung Quất 2, mở rộng công suất thép HRC. Kỳ vọng tăng trưởng mạnh mẽ khi thị trường thép phục hồi và Dung Quất 2 đi vào hoạt động.      
                *   **Bối cảnh ngành & Quan điểm SEPA:** Vị thế dẫn đầu và khả năng mở rộng công suất lớn là động lực tăng trưởng chính. Hưởng lợi từ đầu tư công và phục hồi ngành xây dựng.
                *   **Đánh giá khả quan:** Tiềm năng tăng trưởng doanh thu và lợi nhuận rất cao từ dự án Dung Quất 2 và sự phục hồi của ngành thép.

            *   **[⬆ Có lợi] DPM (Tổng Công ty Phân bón và Hóa chất Dầu khí - Đạm Phú Mỹ):**
                *   **Phân tích cơ bản:** Doanh nghiệp sản xuất phân bón Ure hàng đầu Việt Nam, có lợi thế về nguồn khí đầu vào ổn định từ PVN.
                *   **Kế hoạch/Dự án & Kỳ vọng:** Tối ưu hóa vận hành nhà máy, đa dạng hóa sản phẩm phân bón. Kỳ vọng lợi nhuận ổn định và tăng trưởng từ các sản phẩm mới.
                *   **Bối cảnh ngành & Quan điểm SEPA:** Nhu cầu phân bón luôn ổn định, DPM có lợi thế cạnh tranh về chi phí.
                *   **Đánh giá khả quan:** Tiềm năng tăng trưởng ổn định, được hỗ trợ bởi nhu cầu nông nghiệp và quản lý chi phí tốt.

            *   **[⬆ Có lợi] DCM (Công ty CP Phân bón Dầu khí Cà Mau):**
                *   **Phân tích cơ bản:** Tương tự DPM, DCM cũng là doanh nghiệp sản xuất phân bón Ure lớn, có lợi thế về nguồn khí đầu vào.
                *   **Kế hoạch/Dự án & Kỳ vọng:** Đẩy mạnh sản xuất, mở rộng thị trường xuất khẩu và phát triển các sản phẩm phân bón khác.
                *   **Bối cảnh ngành & Quan điểm SEPA:** Cùng với DPM, DCM hưởng lợi từ nhu cầu phân bón và có lợi thế về nguồn nguyên liệu.
                *   **Đánh giá khả quan:** Tiềm năng tăng trưởng ổn định, được hỗ trợ bởi nhu cầu nông nghiệp và quản lý chi phí tốt.

            *   **[ - Trung tính ] HSG (Công ty CP Tập đoàn Hoa Sen):**
                *   **Phân tích cơ bản:** Nhà sản xuất tôn mạ hàng đầu Việt Nam, có thị phần lớn. Tuy nhiên, biên lợi nhuận dễ biến động theo giá nguyên liệu đầu vào và giá bán.
                *   **Kế hoạch/Dự án & Kỳ vọng:** Tập trung vào mảng cốt lõi là tôn mạ, tối ưu hóa hệ thống phân phối. Kỳ vọng phục hồi khi thị trường xây dựng ấm lại.
                *   **Bối cảnh ngành & Quan điểm SEPA:** Là doanh nghiệp lớn trong ngành, nhưng tính chu kỳ cao và áp lực cạnh tranh.
                *   **Đánh giá khả quan:** Tiềm năng tăng trưởng phụ thuộc nhiều vào chu kỳ ngành thép và giá nguyên liệu.

            *   **[ - Trung tính ] NKG (Công ty CP Thép Nam Kim):**
                *   **Phân tích cơ bản:** Doanh nghiệp sản xuất tôn mạ, tập trung vào thị trường xuất khẩu.
                *   **Kế hoạch/Dự án & Kỳ vọng:** Duy trì và mở rộng thị trường xuất khẩu. Kỳ vọng tăng trưởng khi giá thép hồi phục.
                *   **Bối cảnh ngành & Quan điểm SEPA:** Tương tự HSG, nhưng có tỷ trọng xuất khẩu cao hơn, chịu ảnh hưởng từ chính sách thương mại quốc tế.
                *   **Đánh giá khả quan:** Tiềm năng tăng trưởng phụ thuộc vào chu kỳ ngành thép và thị trường xuất khẩu.

            *   **[ - Trung tính ] HT1 (Công ty CP Xi măng Vicem Hà Tiên):**
                *   **Phân tích cơ bản:** Nhà sản xuất xi măng lớn ở miền Nam, hưởng lợi từ đầu tư công và phục hồi xây dựng.
                *   **Kế hoạch/Dự án & Kỳ vọng:** Tối ưu hóa sản xuất, nâng cao hiệu quả hoạt động. Kỳ vọng tăng trưởng từ các dự án hạ tầng.
                *   **Bối cảnh ngành & Quan điểm SEPA:** Tăng trưởng sẽ đồng pha với ngành xây dựng và đầu tư công, nhưng áp lực cạnh tranh về giá vẫn hiện hữu.
                *   **Đánh giá khả quan:** Tiềm năng tăng trưởng ổn định, nhưng cần vượt qua cạnh tranh về giá.

            *   **[ - Trung tính ] VGS (Công ty CP Ống thép Việt Đức VG Pipe):**
                *   **Phân tích cơ bản:** Sản xuất ống thép và tôn mạ. Cũng hoạt động trong lĩnh vực bất động sản khu công nghiệp.
                *   **Kế hoạch/Dự án & Kỳ vọng:** Mở rộng sản xuất, tận dụng quỹ đất khu công nghiệp.
                *   **Bối cảnh ngành & Quan điểm SEPA:** Hoạt động đa ngành giúp đa dạng hóa doanh thu, nhưng mỗi mảng cần có sự bứt phá.
                *   **Đánh giá khả quan:** Tiềm năng tăng trưởng ổn định từ cả hai mảng kinh doanh.

            *   **[ - Trung tính ] DDV (Công ty CP DAP Vinachem):**
                *   **Phân tích cơ bản:** Sản xuất phân bón DAP, chịu ảnh hưởng từ giá nguyên liệu đầu vào và giá bán trên thị trường thế giới.
                *   **Kế hoạch/Dự án & Kỳ vọng:** Tối ưu hóa sản xuất, quản lý chi phí.
                *   **Bối cảnh ngành & Quan điểm SEPA:** Doanh nghiệp sản xuất hàng hóa cơ bản, biên lợi nhuận biến động mạnh theo giá thế giới.
                *   **Đánh giá khả quan:** Tiềm năng tăng trưởng phụ thuộc vào chu kỳ giá hàng hóa.

            **IV. NGÀNH NĂNG LƯỢNG & HÓA CHẤT**
            Ngành này chịu ảnh hưởng từ chính sách năng lượng, giá dầu thô và nhu cầu điện. Các doanh nghiệp có nguồn năng lượng tái tạo hoặc khả năng tối ưu hóa sản xuất sẽ có lợi thế.

            *   **[⬆ Có lợi] NT2 (Công ty CP Điện lực Dầu khí Nhơn Trạch 2):**
                *   **Phân tích cơ bản:** Nhà máy điện khí hiệu quả, vận hành ổn định. Có lợi thế về chi phí sản xuất thấp trong nhóm nhiệt điện khí.
                *   **Kế hoạch/Dự án & Kỳ vọng:** Duy trì hiệu suất vận hành cao, tối ưu hóa chi phí. Kỳ vọng lợi nhuận ổn định và hưởng lợi khi nhu cầu điện tăng.
                *   **Bối cảnh ngành & Quan điểm SEPA:** Nhu cầu điện tăng trưởng đều đặn ở Việt Nam, NT2 với hiệu suất cao là một trong những lựa chọn tốt.
                *   **Đánh giá khả quan:** Tiềm năng tăng trưởng lợi nhuận ổn định nhờ hiệu quả vận hành và nhu cầu điện tăng.

            *   **[⬆ Có lợi] GEG (Công ty CP Điện Gia Lai):**
                *   **Phân tích cơ bản:** Doanh nghiệp năng lượng tái tạo (thủy điện, điện mặt trời, điện gió), hưởng lợi từ chính sách khuyến khích năng lượng sạch.
                *   **Kế hoạch/Dự án & Kỳ vọng:** Tiếp tục phát triển các dự án năng lượng tái tạo mới, mở rộng công suất. Kỳ vọng tăng trưởng doanh thu và lợi nhuận mạnh mẽ từ các dự án mới.
                *   **Bối cảnh ngành & Quan điểm SEPA:** Xu hướng năng lượng xanh là động lực tăng trưởng mạnh mẽ, GEG có lợi thế tiên phong.
                *   **Đánh giá khả quan:** Tiềm năng tăng trưởng doanh thu và lợi nhuận rất cao từ việc mở rộng các dự án năng lượng tái tạo.

            *   **[ - Trung tính ] BSR (Công ty CP Lọc hóa dầu Bình Sơn):**
                *   **Phân tích cơ bản:** Đơn vị vận hành nhà máy lọc dầu Dung Quất, cung cấp xăng dầu cho thị trường. Chịu ảnh hưởng từ giá dầu thô thế giới và biên lợi nhuận lọc dầu.
                *   **Kế hoạch/Dự án & Kỳ vọng:** Nâng cấp và mở rộng nhà máy lọc dầu Dung Quất, đa dạng hóa sản phẩm.
                *   **Bối cảnh ngành & Quan điểm SEPA:** Doanh nghiệp mang tính chu kỳ cao, phụ thuộc vào biên lợi nhuận lọc dầu.
                *   **Đánh giá khả quan:** Tiềm năng tăng trưởng phụ thuộc vào biên lợi nhuận lọc dầu và giá dầu thế giới.

            **V. NGÀNH HÀNG TIÊU DÙNG & BÁN LẺ**
            Ngành này phụ thuộc vào sức mua của người dân. Các doanh nghiệp có thương hiệu mạnh, hệ thống phân phối rộng khắp và khả năng thích ứng với xu hướng tiêu dùng mới sẽ có lợi thế.

            *   **[⬆ Có lợi] MWG (Công ty CP Đầu tư Thế Giới Di Động):**
                *   **Phân tích cơ bản:** Chuỗi bán lẻ điện thoại, điện máy, bách hóa tổng hợp (Bách Hóa Xanh) hàng đầu Việt Nam. Khả năng mở rộng thị phần và tối ưu hóa vận hành.
                *   **Kế hoạch/Dự án & Kỳ vọng:** Tối ưu hóa chuỗi Bách Hóa Xanh để đạt điểm hòa vốn và có lợi nhuận. Tiếp tục duy trì vị thế dẫn đầu ở các chuỗi điện thoại, điện máy.
                *   **Bối cảnh ngành & Quan điểm SEPA:** Vị thế dẫn đầu thị trường và tiềm năng bứt phá của Bách Hóa Xanh là động lực tăng trưởng chính.
                *   **Đánh giá khả quan:** Tiềm năng tăng trưởng lợi nhuận cao khi Bách Hóa Xanh đạt điểm hòa vốn và mở rộng.

            *   **[⬆ Có lợi] MSN (Công ty CP Tập đoàn Masan):**
                *   **Phân tích cơ bản:** Tập đoàn tiêu dùng đa ngành với hệ sinh thái bán lẻ (WinMart/WinMart+), thực phẩm đồ uống (Masan Consumer), thịt (Masan MEATLife), tài chính.'''
    # return response.text
    return response


if __name__ == "__main__":
    df = load_data_txt()
    df = compute_indicators(df)
    sepa = filter_sepa_technical(df)
    print("Kết quả lọc SEPA (technical-only):", sepa.head())

    report = analyze_stocks(sepa['Ticker'].tolist(), method="SEPA")
    print(report)
