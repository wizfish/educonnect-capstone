# EduConnect Submission Checklist

## 1. Final report
- [ ] Confirm the title page has the ASTU logo, school/department/program hierarchy, Section 1, all seven member names and IDs, and the date.
- [ ] Confirm `report/assets/astu_logo.png` exists before the final build and rebuild the report so the logo is embedded.
- [ ] Verify the first member ID exactly as supplied (`UGR/34398/16`).
- [ ] Confirm no advisor line appears on the title page.
- [ ] Read Sections 7 and 8 and keep the provisional-review caveats unchanged.
- [ ] Confirm Section 7.4, Table 7, and the RRF k sensitivity discussion are present.
- [ ] Confirm the PDF still has 13 pages after any manual edits.
- [ ] Export a fresh PDF from Word if you edit the DOCX.

## 2. Presentation
- [ ] Open `demo/EduConnect_Presentation_Draft.pptx` and read the speaker notes.
- [ ] Confirm there are 9 slides and the opening title slide shows the presenter name.
- [ ] Mention that RRF MRR dipped only at k = 1 and k = 5 and was stable from k = 10 to k = 200.
- [ ] Do not claim lecturer approval or lecturer-reviewed questions.
- [ ] State that 38/40 saved RAG answers used extractive fallback because of Groq HTTP 429 limits.
- [ ] State that automatic citation validity is 0.950, while strict manual citation accuracy is 0.750.
- [ ] Rehearse a 7-10 minute talk and a 3-5 minute live demo.

## 3. Demo preparation
- [ ] Start the FastAPI backend on port 8000.
- [ ] Start the React frontend on port 5173.
- [ ] Run `python .\evaluation\smoke_test_api.py` and confirm all 11 checks pass.
- [ ] Confirm the UI badge says `Source review: pending lecturer approval`.
- [ ] Resize the page at 375px, 768px, and 1440px widths and check for horizontal scrolling.
- [ ] Use `SE101-Q04` as the verified success example.
- [ ] Be ready to explain the `SE101-Q09` wrong-page failure.
- [ ] Do not promise out-of-scope refusal; explain the extractive-gate limitation if asked.
- [ ] If time allows, add screenshots or a short MP4 demo.

## 4. Evidence consistency
- [ ] Do not change reported metrics unless you rerun the evaluation scripts.
- [ ] Keep source approval marked as pending until the lecturer approves it.
- [ ] Keep the question set described as student-authored and pending lecturer review.
- [ ] Keep manual rubric scores described as single-review and assistant-assisted.
- [ ] Keep the RRF sensitivity numbers tied to `rrf_ablation_summary.csv`.
- [ ] Keep the 38/40 extractive-fallback limitation visible in the report and slides.

## 5. Repository and packaging
- [ ] Commit the report, presentation, manifest, and checklist.
- [ ] Confirm `.env`, API keys, `.venv`, `node_modules`, and caches are excluded.
- [ ] Run the packaging script if a clean ZIP is requested.
- [ ] Verify the ZIP opens and does not contain credentials.

## 6. Final submission
- [ ] Submit the PDF report and PPTX presentation in the required portal.
- [ ] Attach the demo video or screenshots if the instructor requests them.
- [ ] Keep the original editable DOCX and PPTX files for revisions.
- [ ] Keep the repository commit hash with your submission notes.
