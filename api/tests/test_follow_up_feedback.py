"""Interview feedback: exactly one graded entry per prepared follow-up, in order."""
from app.schemas.interview_feedback import FollowUpFeedback, QuestionFeedback
from app.schemas.session import SessionQuestion
from app.services.interview_feedback import _align_questions


def test_follow_ups_are_aligned_by_number():
    q = SessionQuestion(id="q1", text="Where is the global maximum?", type="technical", position=1,
                        follow_ups=["How without the function?", "With a genetic algorithm?", "With x uncertainty?"])
    graded = QuestionFeedback(
        question_id="q1", asked=True, relevance=4, quality=3, answer_summary="", strengths=[], gaps=[],
        better_answer_hint="",
        follow_up_feedback=[  # out of order, one missing, one that does not exist
            FollowUpFeedback(number=3, asked=True, score=1, answer_summary="c", better_answer_hint="c"),
            FollowUpFeedback(number=1, asked=True, score=2, answer_summary="a", better_answer_hint="a"),
            FollowUpFeedback(number=7, asked=True, score=5, answer_summary="x", better_answer_hint="x"),
        ],
    )
    [out] = _align_questions([graded], [q])
    assert [f.number for f in out.follow_up_feedback] == [1, 2, 3]
    assert [f.asked for f in out.follow_up_feedback] == [True, False, True]
    assert out.follow_up_feedback[1].score is None


def test_question_without_follow_ups_has_none():
    q = SessionQuestion(id="q2", text="Tell me about yourself.", type="behavioral", position=2)
    [out] = _align_questions([], [q])
    assert out.follow_up_feedback == [] and out.asked is False
