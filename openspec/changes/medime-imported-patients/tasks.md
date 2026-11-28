## 1. MediMe and imported patients

- [x] 1.1 Name, logo mark, icon and home banner from the brand image
- [x] 1.2 Record fields after_call and patient_memory; schema, repository, editor
- [x] 1.3 "Your medical past" in the patient prompt; unit test
- [x] 1.4 Import Brandt and Yilmaz (records, scans, findings with credits, solution, checklist, practice); portraits
- [x] 1.5 Brandt lung sound (mild, synthesized)
- [x] 1.6 After-call "Results of this visit"; report text keeps its columns
- [x] 1.7 Student file hides patient_memory; Neo4j test
- [x] 1.8 Live check: setup creates both, file before and after the call, findings in the token, screenshots without errors
- [x] 1.9 Brandt takes over Thomas Müller's personality (seed version 2); Müller case removed, his calls kept
- [ ] 1.10 User tests a call with each patient

## 2. Demo data, README, home layout

- [x] 2.1 scripts/demo_data.py: graded calls (real grader) dated over a week, tutor review, a student's call to review; all marked demo, --remove deletes it
- [x] 2.2 README: how to run, demo data, five personality video placeholders
- [x] 2.3 Home: introduction left, brand image right (smaller)
- [ ] 2.4 User adds the five videos

## 3. Aylin Demir from package P003, real documents in the file

- [x] 3.1 Demir case takes the P003 story (Lina, 6 months: RSV bronchiolitis, VSD); Aylin keeps personality, voice, portrait; names replaced in texts and image headers; PDFs generated from the renamed texts
- [x] 3.2 Lina's lung sound (fine crackles, about 60/min) and heart sound (VSD murmur, 164/min)
- [x] 3.3 Records carry all their files: the PDF report and every image; PDFs allowed for record documents
- [x] 3.4 Viewer shows images and the embedded PDF first, text folded; full screen with Esc
- [x] 3.5 Setup checks type and storage name of every seed file before writing
- [ ] 3.6 User tests a call with Aylin and the documents
