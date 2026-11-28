# interview-history Specification

## Purpose

Lets each signed-in person look back at their own live interviews: reopen the saved report and transcript, rewatch a recording they chose to keep, delete interviews, and decide how long interviews are kept.

## Requirements

### Requirement: History lists only the person's own interviews
The History page SHALL list the signed-in person's live interviews, newest first, with date, company, role, length and whether a report and a recording exist. It MUST NOT show interviews of anyone else, and expired or deleted interviews MUST NOT appear.

#### Scenario: Two people
- **WHEN** Anna and Ben each did interviews and Anna opens History
- **THEN** she sees only her own interviews

#### Scenario: Someone else's interview by address
- **WHEN** Anna opens the address of one of Ben's interviews
- **THEN** she gets "not found" and no data from it

### Requirement: Reopen report and transcript without a new AI run
Opening an interview from the history SHALL show its saved report and transcript as they were after the call, without generating anything again. An interview without a report SHALL offer to create it once, as after the call.

#### Scenario: Interview with a report
- **WHEN** Anna opens an interview that has a report
- **THEN** the report and the transcript appear immediately and no AI request is made

#### Scenario: Interview without a report
- **WHEN** Anna opens an interview she left before getting feedback
- **THEN** she sees the transcript and a button to get the report

### Requirement: Recordings are saved only on request
After a live interview, the person SHALL be able to save its recording (video or audio) to their history with an explicit action. Without that action nothing is uploaded. Recordings MUST be stored privately in the EU and be viewable only by their owner. A recording MUST be at most 500 MB.

#### Scenario: Saving the recording
- **WHEN** Anna clicks "Save recording in my history" after her call
- **THEN** the recording is uploaded, she sees when it is done, and the interview in her history shows that it has a recording

#### Scenario: Not saving
- **WHEN** Anna leaves the page after the call without saving
- **THEN** no recording of that interview exists anywhere outside her browser

#### Scenario: Upload interrupted
- **WHEN** the upload fails or the page is closed during it
- **THEN** the interview shows no recording, and no partial recording stays stored

### Requirement: Owner can watch a saved recording
The owner SHALL be able to play a saved recording from the history. Playback access MUST be granted per request, for that one recording, for a short time (at most 15 minutes).

#### Scenario: Watching
- **WHEN** Anna opens an interview with a recording
- **THEN** she can play it in the page

#### Scenario: Playback link shared
- **WHEN** a playback link is opened after its 15 minutes have passed
- **THEN** the recording is not returned

### Requirement: Owner can delete an interview
The owner SHALL be able to delete an interview after confirming. Deleting removes it from the history immediately, together with its report, transcript and recording. Deleted recordings MUST be unrecoverable after the storage's safety period of 7 days.

#### Scenario: Deleting
- **WHEN** Anna deletes an interview and confirms
- **THEN** it disappears from her history and its recording can no longer be played

### Requirement: Person chooses how long interviews are kept
Each person SHALL choose a keep time for their interviews: 30 days, 90 days, or until they delete them. New accounts start with 30 days. The keep time is counted from each interview's start and applies to all of the person's interviews, including existing ones, as soon as it is changed.

#### Scenario: Shortening the keep time
- **WHEN** Anna changes her keep time from 90 to 30 days
- **THEN** her interviews older than 30 days disappear from her history

#### Scenario: Keeping until deleted
- **WHEN** Anna chooses "until I delete them"
- **THEN** none of her interviews expire

### Requirement: Expired interviews are deleted automatically
Interviews past their keep time SHALL be hidden immediately and deleted, including their recordings, by an automatic cleanup that runs at least daily.

#### Scenario: Cleanup
- **WHEN** an interview is past its keep time and the cleanup runs
- **THEN** the interview and its recording no longer exist

### Requirement: Removing an account deletes its interviews
When an admin removes an account, that person's interviews and recordings SHALL be deleted. Contributions to the question bank (questions, tips) stay, as before.

#### Scenario: Account removed
- **WHEN** an admin removes Anna's account
- **THEN** her interviews and recordings no longer exist, and her contributed questions remain
