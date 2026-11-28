# weak-spot-dashboard Specification

## Purpose

Shows a signed-in person where they are weakest across their own live interviews, using only the scores in the AI reports of the interviews they still keep.

## Requirements

### Requirement: Progress counts only the person's own reported live interviews
The Progress page SHALL be built only from the signed-in person's live interviews that have a finished AI report and are still kept (not deleted, not expired). Practice answers, colleague star ratings and interviews without a report MUST NOT count. It MUST NOT include anyone else's interviews, also not interviews shared with the person for feedback. Nothing about an interview SHALL remain in Progress after it is deleted or expires.

#### Scenario: Interview without a report
- **WHEN** the person has 4 live interviews and one ended without a report
- **THEN** Progress counts 3 interviews

#### Scenario: Interview deleted
- **WHEN** the person deletes an interview from History
- **THEN** its questions and scores no longer appear in Progress

#### Scenario: Shared with me
- **WHEN** a colleague asked the person for feedback on the colleague's interview
- **THEN** that interview does not count in the person's Progress

### Requirement: Questions answered by type
Progress SHALL show the number of interviews counted and the number of questions answered, in total and split by question type (behavioral, technical, case, system design). A question counts as answered when the report marks it as asked. Types with no answered question SHALL be shown as having no data, not as a score of zero.

#### Scenario: Mixed interview
- **WHEN** a report has 3 asked technical questions, 1 asked behavioral question and 1 question that was not asked
- **THEN** Progress shows 4 questions answered: 3 technical, 1 behavioral

### Requirement: Weakest question type
For each question type with answered questions, Progress SHALL show the average relevance and the average quality (1 to 5, one decimal). The type with the lowest average of the two SHALL be marked as the weak spot. On a tie, the type with more answered questions is marked.

#### Scenario: Technical is weaker
- **WHEN** technical answers average 2.5 and behavioral answers average 3.8
- **THEN** technical is marked as the weak spot

### Requirement: Interview phases and overall trend
Progress SHALL show the average score for the introduction, delivery and the candidate's own questions, each over the interviews where that phase was scored. It SHALL show the overall score of each counted interview in date order.

#### Scenario: Phase that did not happen
- **WHEN** the candidate asked no questions at the end of one interview
- **THEN** that interview is left out of the "your questions" average and the other averages are unaffected

### Requirement: Lowest-scored questions
Progress SHALL list up to 3 answered questions with the lowest score (average of relevance and quality), lowest first, with question text, type, company, date and a link to the interview's History page.

#### Scenario: Opening a weak answer
- **WHEN** the person clicks one of the listed questions
- **THEN** the History page of that interview opens

### Requirement: Small sample and empty state
Progress SHALL say that the picture is not reliable yet while fewer than 3 interviews are counted, and show a short explanation with a link to start a live interview when none are counted.

#### Scenario: First interview
- **WHEN** the person has exactly one interview with a report
- **THEN** the numbers are shown with a note that at least 3 interviews give a reliable picture
