"""
selectors.py - Resilient, Multi-Fallback Selectors for Udemy Business (FPT Polytechnic)
Supports both Vietnamese and English UI variants, data-purpose attributes, and ARIA roles.
"""

# ==============================================================================
# 1. NAVIGATION & TOP BAR SELECTORS
# ==============================================================================
LEARNING_PATHS_NAV_LINKS = [
    'a[href*="/learning-paths"]',
    'a:has-text("Lộ trình học tập")',
    'a:has-text("Learning paths")',
    'button:has-text("Lộ trình học tập")',
    '[data-purpose="learning-paths-nav-item"]',
]

# ==============================================================================
# 2. LEARNING PATH PAGE SELECTORS (Timeline & Courses)
# ==============================================================================
LEARNING_PATH_PROGRESS_CONTAINERS = [
    '[data-purpose="learning-path-progress"]',
    '[data-purpose="progress-bar"]',
    'div:has-text("Tiến độ")',
    'div:has-text("Progress")',
    '[role="progressbar"]',
]

# Timeline Course items on the Learning Path page
LEARNING_PATH_COURSE_ITEMS = [
    # Udemy learning path timeline items
    '[data-purpose="path-step-container"]',
    '[data-purpose="learning-path-item"]',
    '[data-purpose="course-card"]',
    '.path-step-container',
    'div[class*="learning-path-curriculum-item"]',
    'div[class*="timeline-item"]',
    'div[class*="step-card"]',
    'div:has(a[href*="/course/"])',
]

# Selector inside course item to check if it's completed
COURSE_COMPLETED_INDICATORS = [
    # Completed purple checkmark icon / SVG or status indicator
    'svg[class*="completed"]',
    'svg[class*="checked"]',
    '[data-purpose="completed-icon"]',
    '[data-purpose="badge-completed"]',
    'svg[data-purpose*="check"]',
    'span[class*="completed"]',
    'span[class*="checked"]',
    'svg:has(polyline)',
    'svg:has(path[d*="M"])',
]

# Clickable link/card to open course
COURSE_CARD_CLICKABLE = [
    'a[href*="/learn/"]',
    'a[href*="/course/"]',
    'h3 a',
    'h4 a',
    'h3',
    'h4',
    'button[data-purpose="course-title"]',
]

# ==============================================================================
# 3. COURSE PLAYER HEADER & BACK BUTTON
# ==============================================================================
BACK_TO_LEARNING_PATH_BUTTONS = [
    'a:has-text("Quay lại lộ trình")',
    'a:has-text("Back to learning path")',
    'button:has-text("Quay lại lộ trình")',
    'button:has-text("Back to learning path")',
    'a[href*="/learning-paths/"]',
    '[data-purpose="back-to-learning-path"]',
    '[aria-label*="Quay lại lộ trình"]',
    '[aria-label*="Back to learning path"]',
]

# ==============================================================================
# 4. COURSE PLAYER SIDEBAR & SECTIONS
# ==============================================================================
# Sidebar container
SIDEBAR_CONTAINERS = [
    '[data-purpose="course-curriculum"]',
    '[data-purpose="curriculum-section-container"]',
    'aside[aria-label*="Nội dung khóa học"]',
    'aside[aria-label*="Course content"]',
    'div[class*="curriculum-sidebar"]',
    'div:has(> h2:has-text("Nội dung khóa học"))',
    'div:has(> h2:has-text("Course content"))',
]

# Sidebar toggle button (to open sidebar if collapsed)
SIDEBAR_TOGGLE_BUTTONS = [
    'button[data-purpose="open-course-curriculum"]',
    'button[aria-label*="Nội dung khóa học"]',
    'button[aria-label*="Course content"]',
    'button:has-text("Nội dung khóa học")',
    'button:has-text("Course content")',
    '[data-purpose="curriculum-drawer-toggle"]',
]

# "Only show selected sections" toggle
ONLY_SELECTED_SECTIONS_TOGGLE = [
    'input[type="checkbox"][id*="selected-sections"]',
    'label:has-text("Chỉ hiển thị các phần đã chọn") input',
    'label:has-text("Only show selected sections") input',
    '[data-purpose="selected-sections-toggle"]',
    'button[role="switch"]',
]

# Section Accordion Containers
SECTION_CONTAINERS = [
    '[data-purpose="section-panel"]',
    'div[class*="section--panel"]',
    'div[class*="section-container"]',
    'div[data-purpose*="section"]',
    'div:has(> button[data-purpose*="section-heading"])',
    'div:has(> [class*="section--section-title"])',
]

# Section Header / Accordion Button
SECTION_HEADER_BUTTONS = [
    'button[data-purpose="section-heading"]',
    'button[class*="section--section-heading"]',
    'button[aria-controls*="section"]',
    'div[class*="section-heading"] button',
    'h3 button',
    'button:has([class*="section-title"])',
]

# Section Title Text
SECTION_TITLE_TEXT = [
    '[data-purpose="section-title"]',
    'span[class*="section--section-title"]',
    'h3',
    'h4',
]

# Section Progress Text (e.g. "13 / 13", "4 / 7", "0 / 6")
SECTION_PROGRESS_TEXT = [
    '[data-purpose="section-progress"]',
    'span[class*="section--section-progress"]',
    'span:has-text("/")',
    'div[class*="section--section-meta"]',
]

# ==============================================================================
# 5. LECTURE ITEM SELECTORS (Inside Section)
# ==============================================================================
LECTURE_ITEMS = [
    '[data-purpose="curriculum-item"]',
    'li[class*="curriculum-item"]',
    'div[class*="curriculum-item"]',
    'li[data-purpose*="item"]',
    'a[data-purpose*="item"]',
    'li:has(input[type="checkbox"])',
    'div:has(input[type="checkbox"])',
]

# Checkbox inside lecture item (determines completion)
LECTURE_CHECKBOX = [
    'input[type="checkbox"]',
    '[data-purpose="curriculum-item-checkbox"]',
    '[role="checkbox"]',
    'svg[data-purpose*="check"]',
    'span[class*="checkbox"]',
]

# Lecture item clickable title / row (to switch to this lecture)
LECTURE_CLICKABLE = [
    'a[class*="item-link"]',
    'a[href*="/learn/lecture/"]',
    'a[href*="/learn/quiz/"]',
    'a[href*="/learn/practice/"]',
    'button[class*="item-link"]',
    '[data-purpose="item-title"]',
    'span[class*="item-title"]',
    'a',
]

# ==============================================================================
# 6. CONTENT AREA & PLAYER SELECTORS
# ==============================================================================
# Video Element & Container
VIDEO_ELEMENT = [
    'video.vjs-tech',
    'video',
    '[data-purpose="video-player"] video',
]

VIDEO_CONTAINER = [
    '.video-player--video-player',
    '[data-purpose="video-player"]',
    '.vjs-tech',
    '.video-js',
]

# Video Play Button
VIDEO_PLAY_BUTTON = [
    'button[data-purpose="video-play-button-initial"]',
    'button[data-purpose="play-toggle"]',
    'button[data-purpose="play-button"]',
    '[class*="video-play-button-initial"]',
    'button.vjs-play-control',
    'button[aria-label="Play"]',
    'button[aria-label="Phát"]',
    '.vjs-big-play-button',
]

# Video Progress / Scrubber Bar
VIDEO_PROGRESS_BAR = [
    'div[data-purpose="video-progress-bar"]',
    'div.vjs-progress-holder',
    'div.vjs-progress-control',
    'div[role="slider"]',
]

# Article / Document Container
ARTICLE_CONTAINER = [
    '[data-purpose="safely-set-inner-html:article-view:content"]',
    '[data-purpose="article-view"]',
    'div[class*="article-view--content"]',
    'div[class*="text-viewer"]',
    'div[class*="article-content"]',
]

# Quiz Elements
QUIZ_CONTAINER = [
    '[data-purpose="quiz-container"]',
    '[data-purpose="practice-test-container"]',
    'div[class*="quiz-container"]',
    'div[class*="practice-test"]',
]

QUIZ_START_BUTTON = [
    'button[data-purpose="start-or-resume-quiz"]',
    'button[data-purpose="retry-button"]',
    'button:has-text("Bắt đầu làm trắc nghiệm")',
    'button:has-text("Tiếp tục làm trắc nghiệm")',
    'button:has-text("Thử làm lại trắc nghiệm")',
    'button:has-text("Bắt đầu bài trắc nghiệm")',
    'button:has-text("Bắt đầu bài kiểm tra thực hành")',
    'button:has-text("Bắt đầu")',
    'button:has-text("Start quiz")',
    'button:has-text("Start test")',
    'button:has-text("Tiếp tục")',
    'button:has-text("Resume")',
    'button:has-text("Làm lại")',
    'button:has-text("Retake")',
    '[data-purpose="start-quiz-button"]',
]

QUIZ_ANSWER_OPTIONS = [
    'input[type="radio"]',
    'input[type="checkbox"]',
    'label[class*="answer"]',
    '[data-purpose="quiz-answer"]',
    'li[class*="answer-option"]',
]

QUIZ_SUBMIT_OR_NEXT_BUTTON = [
    'button[data-purpose="next-question-button"]',
    'button:has-text("Kiểm tra đáp án")',
    'button:has-text("Xem kết quả")',
    'button:has-text("Câu hỏi tiếp theo")',
    'button:has-text("Next question")',
    'button:has-text("Tiếp theo")',
    'button:has-text("Next")',
    'button:has-text("Tiếp tục")',
    'button:has-text("Check answer")',
    'button:has-text("Hoàn thành bài trắc nghiệm")',
    'button:has-text("Finish quiz")',
    'button:has-text("Nộp bài")',
    'button:has-text("Submit")',
    '[data-purpose="quiz-submit-button"]',
]

# ==============================================================================
# 7. MODALS, POPUPS, INTERSTITIALS (Auto-Dismiss)
# ==============================================================================
MODAL_DISMISS_BUTTONS = [
    # "Lên lịch thời gian học" (Schedule learning time) or other prompts
    'button[aria-label="Đóng"]',
    'button[aria-label="Close"]',
    'button:has-text("Để sau")',
    'button:has-text("Maybe later")',
    'button:has-text("Bỏ qua")',
    'button:has-text("Dismiss")',
    'button:has-text("Không phải bây giờ")',
    'button:has-text("Not now")',
    'button:has-text("Đóng")',
    'button:has-text("Thử lại")',
    'button:has-text("Retry")',
    'button:has-text("Close")',
    '[data-purpose="modal-dismiss-button"]',
    '[data-purpose="dont-ask-again-checkbox"]',
    '.ud-modal-close-button',
]

# Auto-advance interstitial countdown (e.g., "Bài giảng tiếp theo sau 3... 2... 1...")
AUTO_ADVANCE_CANCEL_BUTTON = [
    'button:has-text("Hủy")',
    'button:has-text("Cancel")',
    '[data-purpose="cancel-auto-advance"]',
    'button[aria-label*="Hủy"]',
]
