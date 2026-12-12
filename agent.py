import os
import re
import time
import subprocess
from PIL import Image
from google import genai
from playwright.sync_api import sync_playwright

# ================= CONFIGURATION =================
GEMINI_API_KEY = "PASTE_YOUR_GEMINI_API_KEY_HERE"
GA6_URL = "PASTE_YOUR_GA6_ASSIGNMENT_URL_HERE"
GITHUB_PAGES_URL = "https://<YOUR-GITHUB-USERNAME>.github.io/tds-ga6-chart/"

# Selectors (Verify these on your GA6 page)
CHECK_TEXT = "No chart currently available"
# Playwright locators relative to the Question 2 section
INPUT_SELECTOR = "input[type='text'], input[type='url']"
SUBMIT_BTN_SELECTOR = "button:has-text('Check'), button:has-text('Save')"
# =================================================

client = genai.Client(api_key=GEMINI_API_KEY)


def generate_chart_html(image_path: str, question_instructions: str) -> str:
    """Sends the captured screenshot and instructions to Gemini to build index.html."""
    img = Image.open(image_path)
    prompt = f"""
You are an expert data visualization developer.
Look at the attached screenshot of a chart and the accompanying assignment instructions:

--- INSTRUCTIONS ---
{question_instructions}
--------------------

Task:
1. Carefully extract all data points, labels, titles, axis ranges, legends, colors, and chart type from the image.
2. Write a complete, self-contained single-file `index.html` using Chart.js (via CDN) or Plotly.js (via CDN) or inline SVG that faithfully recreates this exact chart and satisfies every instruction in the prompt.
3. Make sure the chart renders immediately on page load with no external local file dependencies.
4. Output ONLY valid HTML code starting with <!DOCTYPE html> and ending with </html>. Do not include markdown fences or explanations.
"""
    response = client.models.generate_content(
        model="gemini-2.5-flash",
        contents=[img, prompt],
    )
    html_code = response.text.strip()
    # Strip markdown code blocks if the model includes them
    html_code = re.sub(r"^```html\s*", "", html_code, flags=re.IGNORECASE)
    html_code = re.sub(r"\s*```$", "", html_code)
    return html_code


def publish_to_github(html_content: str):
    """Writes index.html, commits, and pushes to GitHub."""
    with open("index.html", "w", encoding="utf-8") as f:
        f.write(html_content)

    subprocess.run(["git", "add", "index.html"], check=True)
    subprocess.run(["git", "commit", "-m", "Auto-publish GA6 chart"], check=True)
    subprocess.run(["git", "push"], check=True)
    print("Pushed index.html to GitHub!")


def main():
    with sync_playwright() as p:
        # Saves login cookies in ./browser_profile so you stay logged in
        context = p.chromium.launch_persistent_context(
            user_data_dir="./browser_profile",
            headless=False,
            viewport={"width": 1280, "height": 900},
        )
        page = context.new_page()
        page.goto(GA6_URL)

        print("\n>>> ACTION REQUIRED: Log into your IITM student account in the browser window if not already logged in.")
        print(">>> Once you see Question 2 on screen, press ENTER here in the terminal to arm the sleep watcher...")
        input()

        print("Agent armed! Monitoring every 15 seconds while you sleep...")

        while True:
            try:
                page_text = page.inner_text("body")

                if CHECK_TEXT not in page_text:
                    print(f"\n[{time.strftime('%H:%M:%S')}] CHART DETECTED!")
                    time.sleep(2)  # Wait 2s for animations/rendering to finish

                    # Capture full page screenshot for Gemini
                    screenshot_file = "captured_question.png"
                    page.screenshot(path=screenshot_file, full_page=True)

                    # Ask Gemini to recreate the chart as index.html
                    print("Sending screenshot to Gemini 2.5 Flash...")
                    html_output = generate_chart_html(screenshot_file, page_text)

                    # Push to GitHub
                    publish_to_github(html_output)

                    # Wait 45 seconds for GitHub Pages to build & deploy
                    print("Waiting 45 seconds for GitHub Pages deployment...")
                    time.sleep(45)

                    # Locate the input field near Question 2 and submit
                    # Uses the last visible text input or adjusts to the specific question input
                    inputs = page.locator(INPUT_SELECTOR)
                    target_input = inputs.last
                    target_input.fill(GITHUB_PAGES_URL)

                    submit_btn = page.locator(SUBMIT_BTN_SELECTOR).last
                    submit_btn.click()

                    time.sleep(5)
                    page.screenshot(path="final_submission.png", full_page=True)
                    print(f"[{time.strftime('%H:%M:%S')}] Submitted {GITHUB_PAGES_URL}! Check final_submission.png in the morning.")
                    break

                else:
                    print(f"[{time.strftime('%H:%M:%S')}] Still waiting... ('{CHECK_TEXT}')")

            except Exception as e:
                print(f"[{time.strftime('%H:%M:%S')}] Error occurred (retrying): {e}")

            time.sleep(15)


if __name__ == "__main__":
    main()
