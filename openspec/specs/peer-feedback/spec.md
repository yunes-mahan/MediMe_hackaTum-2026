# peer-feedback Specification

## Purpose

Lets a person ask colleagues registered in the tool for a star rating and written feedback on one of their live interviews, gives those colleagues access to that interview only, and tells both sides in the app when something needs their attention.

## Requirements

### Requirement: Owner asks a registered colleague by name
The owner of a finished, not expired live interview SHALL be able to ask a colleague for feedback from the interview's end screen and from its History page. Typing at least 2 characters of a name or email SHALL suggest up to 10 matching active accounts. The owner MUST NOT be able to ask themselves, a disabled, removed or not yet signed-in account, or the same colleague twice for the same interview while a request is open. At most 5 colleagues can be asked per interview.

#### Scenario: Name suggestions
- **WHEN** the owner types "ann" in "Ask a colleague"
- **THEN** active accounts whose name or email contains "ann" are suggested with name and email, without the owner and without disabled accounts

#### Scenario: Asking twice
- **WHEN** the owner asks Anna again for the same interview while her request is open
- **THEN** the request is refused with "Anna has already been asked"

### Requirement: Asked colleague sees the whole interview, and only that
A colleague with an open or answered request SHALL see that interview's company, role, date, length, report, transcript and recording (if the owner saved one). They MUST NOT see the owner's other interviews or settings. Access MUST end when the owner withdraws the request, deletes the interview or the interview expires; after that the interview answers "not found" for the colleague.

#### Scenario: Watching the recording
- **WHEN** Anna opens a shared interview that has a saved recording
- **THEN** she can play it through a short-lived read-only link

#### Scenario: Withdrawn
- **WHEN** the owner withdraws Anna's request and Anna opens the interview again
- **THEN** she gets "not found" and the interview is gone from her "Shared with me" list

#### Scenario: Someone not asked
- **WHEN** a colleague who was not asked opens the interview's address
- **THEN** they get "not found"

### Requirement: Colleague writes or declines feedback
The asked colleague SHALL be able to give an overall rating of 1 to 5 stars together with written feedback (20 to 5000 characters), or decline the request. Both the rating and the text are required. They SHALL be able to change both later while the interview exists. There is no rating of the interviewer.

#### Scenario: Giving feedback
- **WHEN** Anna writes her feedback and sends it
- **THEN** the request shows as answered with her stars, text, name and date

#### Scenario: Missing stars
- **WHEN** Anna writes feedback but picks no stars
- **THEN** it is not sent and she is asked to pick a rating

#### Scenario: Declining
- **WHEN** Anna declines
- **THEN** the request shows as declined to the owner, and Anna no longer sees the interview

### Requirement: Owner sees all feedback on the interview
The interview's History page SHALL list every request with colleague name, state (waiting, answered, declined), the star rating and the feedback text, and let the owner withdraw open or answered requests.

#### Scenario: Two colleagues
- **WHEN** Anna answered and Ben has not yet
- **THEN** the owner sees Anna's feedback and Ben as waiting

### Requirement: In-app notifications
The header SHALL show a bell with the number of unread notifications. A colleague SHALL be notified when they are asked; the owner SHALL be notified when feedback arrives (first time only) or a request is declined. Opening a notification SHALL go to the interview and mark it read. New notifications SHALL appear within about a minute without reloading the page. Notifications MUST only be visible to their recipient and SHALL be kept for 90 days.

#### Scenario: Being asked
- **WHEN** the owner asks Anna
- **THEN** within about a minute Anna's bell shows 1, and clicking it opens the shared interview

#### Scenario: Feedback arrives
- **WHEN** Anna sends feedback
- **THEN** the owner's bell shows a notification that opens the interview's History page at the feedback

### Requirement: "Shared with me" list
A signed-in person SHALL reach, from the main menu, a list of interviews they were asked about, with owner name, company, role, date and state, split into requests waiting for them and the ones they answered (with their stars). The menu entry SHALL show the number of requests waiting for them.

#### Scenario: Open request
- **WHEN** Anna has one open and one answered request
- **THEN** both are listed, the open one first

### Requirement: Feedback is deleted with the interview
Deleting an interview, its expiry, and removing the owner's account MUST delete its requests, feedback and the notifications that point to it. Removing a colleague's account MUST delete their open requests and notifications; feedback they already gave stays with the interview, shown as from "a former colleague".

#### Scenario: Interview expires
- **WHEN** an interview with two answered requests passes its keep time
- **THEN** the interview, both feedbacks and their notifications are deleted

#### Scenario: Colleague removed
- **WHEN** Anna's account is removed after she answered
- **THEN** the owner still sees the feedback, from "a former colleague"
