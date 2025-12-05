import os
import re
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from bs4 import BeautifulSoup
from pathlib import Path

# -----------------------------------------
# 읽어온 HTML을 표준 서식(제공된 샘플)로 감싸는 템플릿
# -----------------------------------------
# -----------------------------------------
# 읽어온 HTML을 표준 서식(제공된 샘플)로 감싸는 템플릿
# -----------------------------------------
STANDARD_TEMPLATE_HEAD = """
<!DOCTYPE html>
<html>
<head>
<meta http-equiv="Content-Type" content="text/html; charset=UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>실전 연습문제</title>
<style>
@import url('https://cdn.jsdelivr.net/gh/orioncactus/pretendard/dist/web/static/pretendard.css');

:root {{
    --primary-color: #4f46e5;
    --bg-color: #f3f4f6;
    --card-bg: #ffffff;
    --text-main: #1f2937;
    --text-sub: #4b5563;
    --border-color: #e5e7eb;
    --correct-color: #10b981;
}}

body {{
    font-family: Pretendard,-apple-system,BlinkMacSystemFont,system-ui,Roboto,sans-serif;
    background-color: var(--bg-color);
    color: var(--text-main);
    line-height: 1.6;
    margin: 0; padding: 40px 20px;
}}
.container {{
    max-width: 800px; margin: 0 auto; background: var(--card-bg);
    padding: 60px; border-radius: 20px;
    box-shadow: 0 10px 25px -5px rgba(0,0,0,0.1), 
                0 8px 10px -6px rgba(0,0,0,0.1);
}}
h1 {{ font-size: 2.2rem; font-weight: 800; color: #111827; margin-bottom: 1rem; text-align: center; }}
.subtitle {{ text-align: center; color: var(--text-sub); margin-bottom: 3rem; font-size:1.1rem; }}

.quiz-item {{
    background:#fff; border:1px solid var(--border-color);
    border-radius: 12px; padding:24px; margin-bottom:24px;
}}
.quiz-header {{ display:flex; justify-content:space-between; margin-bottom:12px; }}
.quiz-type {{ background:#e0e7ff; color:#4338ca; padding:4px 10px; border-radius:6px; font-weight:600; }}
.quiz-difficulty {{ color:#6b7280; font-weight:500; }}
h3 {{ font-size:1.25rem; font-weight:700; margin-bottom:16px; }}
.quiz-body {{ margin-bottom:20px; font-size:1.05rem; }}
.options {{ background:#f9fafb; padding:16px; border-radius:8px; margin-bottom:20px; }}

summary {{ cursor:pointer; color:var(--primary-color); font-weight:600; padding:8px 0; user-select:none; }}
.answer-box {{ background:#ecfdf5; border:1px solid #a7f3d0; border-radius:8px; padding:16px; margin-top:12px; }}
.btn-home {{
    display:inline-block; margin-top:40px; text-decoration:none; color:var(--text-sub);
    font-weight:500; border:1px solid var(--border-color); padding:10px 20px; border-radius:8px;
}}
.btn-home:hover {{ background:#f3f4f6; color:var(--text-main); }}
</style>
</head>
<body>
<div class="container">
<h1>실전 연습문제</h1>
<div class="subtitle">{subtitle}</div>
"""

STANDARD_TEMPLATE_TAIL = """
<div style="text-align:center;">
    <a href="easy_explanation.html" class="btn-home">← 해설서로 돌아가기</a>
</div>
</div>
</body>
</html>
"""

# -----------------------------------------
# 정규식 컴파일 및 매핑 상수
# -----------------------------------------
# 1~5, A~E, ㄱ~ㅁ 지원
OPTION_PATTERN = re.compile(r"^\(?([1-5A-Eeㄱ-ㅁ])\)?[\.\)]\s*")
OPTION_KEY_PATTERN = re.compile(r"^\(?([1-5A-Eeㄱ-ㅁ])\)?")
MAPPING = {
    "1":"①","2":"②","3":"③","4":"④","5":"⑤",
    "A":"①","B":"②","C":"③","D":"④","E":"⑤",
    "a":"①","b":"②","c":"③","d":"④","e":"⑤",
    "ㄱ":"①","ㄴ":"②","ㄷ":"③","ㄹ":"④","ㅁ":"⑤"
}

# -----------------------------------------
# 보기 번호 통일 함수
# -----------------------------------------
def normalize_options(section, soup):
    # 0. 리스트(ol, ul)로 된 보기 처리
    # 이미 <ol><li>...</li></ol> 형태로 되어 있는 경우를 <p>① ...</p> 형태로 변환
    lists = section.find_all(['ol', 'ul'])
    for lst in lists:
        li_tags = lst.find_all('li')
        if not li_tags:
            continue
            
        # 리스트 항목들을 순서대로 ①, ②, ③... 으로 변환
        # MAPPING의 값들을 순서대로 가져오기 위해 리스트 정의
        circled_numbers = ["①", "②", "③", "④", "⑤"]
        
        # 새로 생성할 p태그들을 담을 리스트
        new_paragraphs = []
        
        for idx, li in enumerate(li_tags):
            if idx >= len(circled_numbers):
                break # 5개 초과하는 보기는 처리하지 않음 (혹은 그대로 둠)
                
            text = li.get_text().strip()
            
            # 만약 텍스트가 이미 "1. ..." 처럼 번호로 시작한다면 번호 제거
            # 예: "1. 사과" -> "사과"
            match = OPTION_PATTERN.match(text)
            if match:
                text = OPTION_PATTERN.sub("", text).strip()
            
            new_p = soup.new_tag("p")
            new_p.string = f"{circled_numbers[idx]} {text}"
            new_paragraphs.append(new_p)
            
        # 변환된 p태그들을 리스트 태그(ol/ul) 바로 앞에 삽입
        for new_p in new_paragraphs:
            lst.insert_before(new_p)
            
        # 원래 리스트 태그 제거
        lst.decompose()

    # 1. 보기 분리 (Split Options)
    # <br>로 나뉘어 있거나, 한 줄에 뭉쳐있는 보기를 각각의 <p> 태그로 분리합니다.
    # 리스트를 미리 확보하여 순회 중 수정에 의한 부작용 방지
    paragraphs = list(section.find_all("p"))
    
    for p in paragraphs:
        # <br> 태그 등을 줄바꿈으로 변환하여 텍스트 추출
        text = p.get_text(separator="\n").strip()
        
        # 1-1. 한 줄에 뭉친 보기("1. A 2. B")가 있다면 줄바꿈 추가
        # 정규식: (공백) + (전방탐색: 보기번호패턴)
        text = re.sub(r"(\s+)(?=\(?([1-5A-Eeㄱ-ㅁ])\)?[\.\)])", "\n", text)
        
        lines = [line.strip() for line in text.split('\n') if line.strip()]
        
        # 분리된 라인들 중 보기 패턴으로 시작하는 것이 2개 이상인지 확인
        option_lines = []
        option_count = 0
        
        for line in lines:
            if OPTION_PATTERN.match(line):
                option_count += 1
        
        # 보기가 2개 이상 포함된 문단이라면 분리 대상
        if option_count >= 2:
            # 기존 p태그 바로 뒤에 새로운 p태그들을 삽입하고, 기존 p태그는 제거
            current_element = p
            for line in lines:
                new_p = soup.new_tag("p")
                new_p.string = line
                current_element.insert_after(new_p)
                current_element = new_p
            
            # 기존 p태그 제거
            p.decompose()

    # 2. 보기 번호 통일 (Normalization)
    # 이제 모든 보기가 각각의 p태그로 분리되었으므로 기존 로직 수행
    option_tags = section.find_all("p")
    options = []
    
    # 보기 후보 식별
    for p in option_tags:
        text = p.get_text().strip()
        if OPTION_PATTERN.match(text):
            options.append(p)

    # 3개 이상이면 객관식으로 간주하고 변환
    if len(options) >= 3:
        for p in options:
            text = p.get_text().strip()
            match = OPTION_KEY_PATTERN.match(text)
            if match:
                key = match.group(1)
                if key in MAPPING:
                    # 기존 번호 패턴 제거 후 매핑된 문자로 교체
                    new_text = OPTION_PATTERN.sub(f"{MAPPING[key]} ", text, count=1)
                    p.string = new_text

# -----------------------------------------
# HTML 파일 후처리
# -----------------------------------------
def process_html(input_path, output_path):
    try:
        with open(input_path, "r", encoding="utf-8") as f:
            soup = BeautifulSoup(f.read(), "html.parser")

        body_content = soup.body
        if not body_content:
            return False # body가 없는 경우 처리

        quiz_items = body_content.find_all("div", class_="quiz-item")

        for section in quiz_items:
            normalize_options(section, soup)

        # 소제목(폴더명) 추출
        # output_path는 pathlib.Path 객체이거나 문자열일 수 있음. 안전하게 처리.
        if isinstance(output_path, str):
            folder_name = os.path.basename(os.path.dirname(output_path))
        else:
            folder_name = output_path.parent.name
            
        # 템플릿에 소제목 적용
        # CSS 중괄호 충돌 방지를 위해 템플릿의 CSS 부분 중괄호를 {{ }}로 이스케이프 처리했음
        head_html = STANDARD_TEMPLATE_HEAD.format(subtitle=folder_name)

        # 리스트를 사용하여 문자열 연결 최적화
        html_fragments = [head_html]
        for q in quiz_items:
            html_fragments.append(str(q))
        html_fragments.append(STANDARD_TEMPLATE_TAIL)

        final_html = "".join(html_fragments)

        with open(output_path, "w", encoding="utf-8") as f:
            f.write(final_html)
        return True
    except Exception:
        print(f"Error processing {input_path}:")
        traceback.print_exc()
        return False

# -----------------------------------------
# 작업 스레드
# -----------------------------------------
def processing_thread(input_root, output_root, progress_var, status_var, finish_callback):
    input_path = Path(input_root)
    output_path = Path(output_root)
    
    # pathlib의 rglob을 사용하여 재귀적으로 파일 탐색
    target_files = list(input_path.rglob("practice_quiz.html"))
    total_files = len(target_files)
    
    if total_files == 0:
        finish_callback(0)
        return

    count = 0
    for i, file_path in enumerate(target_files):
        try:
            # 상대 경로 계산
            relative_path = file_path.relative_to(input_path)
            
            # 파일명 변경: practice_quiz.html -> practice_quiz_{폴더명}.html
            parent_folder_name = file_path.parent.name
            new_filename = f"practice_quiz_{parent_folder_name}.html"
            
            # 저장 경로 설정 (폴더 구조 유지)
            dest_path = output_path / relative_path.parent / new_filename
            
            # 대상 디렉토리 생성
            dest_path.parent.mkdir(parents=True, exist_ok=True)
            
            if process_html(file_path, dest_path):
                count += 1
            
            # 진행률 업데이트
            progress = (i + 1) / total_files * 100
            progress_var.set(progress)
            status_var.set(f"처리 중: {file_path.name} ({i+1}/{total_files})")
            
        except Exception as e:
            print(f"Error in thread loop: {e}")

    finish_callback(count)

# -----------------------------------------
# GUI 클래스
# -----------------------------------------
class QuizFormatterApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Practice Quiz HTML 서식 통일 자동화 (Optimized)")
        self.root.geometry("600x350")

        self.input_path_var = tk.StringVar()
        self.output_path_var = tk.StringVar()
        self.status_var = tk.StringVar(value="대기 중...")
        self.progress_var = tk.DoubleVar()

        self._create_widgets()

    def _create_widgets(self):
        padding = {'padx': 10, 'pady': 5}
        
        # Input Section
        frame_input = tk.Frame(self.root)
        frame_input.pack(fill='x', **padding)
        tk.Label(frame_input, text="원본 HTML 폴더").pack(anchor='w')
        
        input_box = tk.Frame(frame_input)
        input_box.pack(fill='x')
        tk.Entry(input_box, textvariable=self.input_path_var).pack(side='left', fill='x', expand=True)
        tk.Button(input_box, text="선택", command=self.select_input_folder).pack(side='right', padx=(5, 0))

        # Output Section
        frame_output = tk.Frame(self.root)
        frame_output.pack(fill='x', **padding)
        tk.Label(frame_output, text="결과 저장 폴더").pack(anchor='w')
        
        output_box = tk.Frame(frame_output)
        output_box.pack(fill='x')
        tk.Entry(output_box, textvariable=self.output_path_var).pack(side='left', fill='x', expand=True)
        tk.Button(output_box, text="선택", command=self.select_output_folder).pack(side='right', padx=(5, 0))

        # Progress Section
        frame_progress = tk.Frame(self.root)
        frame_progress.pack(fill='x', padx=10, pady=20)
        self.progress_bar = ttk.Progressbar(frame_progress, variable=self.progress_var, maximum=100)
        self.progress_bar.pack(fill='x')
        tk.Label(frame_progress, textvariable=self.status_var).pack(pady=(5, 0))

        # Action Button
        self.btn_run = tk.Button(self.root, text="변환 실행", command=self.run_process, height=2, bg="#4f46e5", fg="white", font=("bold", 12))
        self.btn_run.pack(fill='x', padx=20, pady=10)

    def select_input_folder(self):
        folder = filedialog.askdirectory()
        if folder:
            self.input_path_var.set(folder)

    def select_output_folder(self):
        folder = filedialog.askdirectory()
        if folder:
            self.output_path_var.set(folder)

    def run_process(self):
        input_root = self.input_path_var.get()
        output_root = self.output_path_var.get()

        if not input_root or not output_root:
            messagebox.showerror("오류", "두 폴더를 모두 선택하세요.")
            return

        self.btn_run.config(state='disabled')
        self.progress_var.set(0)
        
        # 스레드 시작
        t = threading.Thread(target=processing_thread, args=(input_root, output_root, self.progress_var, self.status_var, self.on_finished))
        t.start()

    def on_finished(self, count):
        self.root.after(0, lambda: self._finish_ui(count))

    def _finish_ui(self, count):
        self.btn_run.config(state='normal')
        self.status_var.set("완료")
        messagebox.showinfo("완료", f"{count}개의 HTML 파일이 변환되었습니다.")

if __name__ == "__main__":
    root = tk.Tk()
    app = QuizFormatterApp(root)
    root.mainloop()
