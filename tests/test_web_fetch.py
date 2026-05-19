from sat_agent.web_fetch import discover_official_sat_papers, discover_official_sat_scoring_guides


def test_discover_official_sat_papers_filters_to_sat_test_pdfs() -> None:
    html = """
<a href="/media/pdf/sat-practice-test-4-digital.pdf">SAT Practice Test 4-Digital</a>
<a href="/media/pdf/scoring-sat-practice-test-4-digital.pdf">Scoring Your SAT Practice Test 4-Digital</a>
<a href="/media/pdf/sat-practice-test-4-answer-explanations-digital.pdf">SAT Practice Test 4 Answer Explanations-Digital</a>
<a href="/media/pdf/psat-nmsqt-practice-test-1.pdf">PSAT/NMSQT Practice Test 1</a>
"""

    papers = discover_official_sat_papers(
        html,
        "https://satsuite.collegeboard.org/practice/practice-tests/paper",
    )

    assert len(papers) == 1
    assert papers[0].title == "SAT Practice Test 4-Digital"
    assert papers[0].url == "https://satsuite.collegeboard.org/media/pdf/sat-practice-test-4-digital.pdf"


def test_discover_official_sat_scoring_guides() -> None:
    html = """
<a href="/media/pdf/sat-practice-test-4-digital.pdf">SAT Practice Test 4-Digital</a>
<a href="/media/pdf/scoring-sat-practice-test-4-digital.pdf">Scoring Your SAT Practice Test 4-Digital</a>
<a href="/media/pdf/scoring-psat-nmsqt-practice-test-1.pdf">Scoring Your PSAT/NMSQT Practice Test 1</a>
"""

    guides = discover_official_sat_scoring_guides(
        html,
        "https://satsuite.collegeboard.org/practice/practice-tests/paper",
    )

    assert len(guides) == 1
    assert guides[0].url == "https://satsuite.collegeboard.org/media/pdf/scoring-sat-practice-test-4-digital.pdf"
