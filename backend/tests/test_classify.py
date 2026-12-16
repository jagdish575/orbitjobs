import pytest

from agents.classify import classify_category, classify_seniority


@pytest.mark.parametrize(
    "title,dept,text,slug",
    [
        ("Senior Backend Engineer", "Engineering", "", "software-development"),
        ("Registered Nurse – ICU", None, "", "healthcare"),
        ("Account Executive, Mid-Market", "Sales", "", "sales"),
        ("ML Research Scientist", None, "", "ai-machine-learning"),
        ("Staff Data Engineer", "Data", "", "data-science"),
        ("Intern, Marketing", None, "", "marketing"),
        ("Product Designer", "Design", "", "design"),
        ("Security Engineer, Cloud", None, "", "cybersecurity"),
        ("Accounts Payable Specialist", "Finance", "", "accounting"),
        ("Customer Support Specialist", None, "", "customer-support"),
        ("Recruiter", "People", "", "human-resources"),
        ("Product Manager, Payments", "Product", "", "product-management"),
        ("Site Reliability Engineer", None, "", "it-infrastructure"),
        ("Xyzzy Plugh", None, "lorem ipsum", None),
    ],
)
def test_classify_category(title, dept, text, slug):
    assert classify_category(title, dept, text) == slug


@pytest.mark.parametrize(
    "title,years,level",
    [
        ("Senior Backend Engineer", None, "senior"),
        ("Staff Data Engineer", None, "lead"),
        ("Intern, Marketing", None, "intern"),
        ("Junior Developer", None, "junior"),
        ("Principal Engineer", None, "principal"),
        ("VP of Sales", None, "executive"),
        ("Engineering Manager", None, "lead"),
        ("Software Engineer", 6, "senior"),
        ("Software Engineer", 2, "mid"),
        ("Software Engineer", None, None),
        ("Head of Design", None, "executive"),
        ("Associate Backend Engineer", None, "junior"),
    ],
)
def test_classify_seniority(title, years, level):
    assert classify_seniority(title, years) == level
