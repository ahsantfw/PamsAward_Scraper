"""Quick test of URL parsing functionality."""

from src.pams_scraper.url_parse import extract_url_from_onclick

# Test cases from the actual PAMS site
test_cases = [
    # URL-encoded relative path
    (
        'javascript:OpenPopupWithMenuBar("..%2f..%2fInterface%2fCommon%2fViewPublicAbstract.aspx%3frv%3d8fc352e1-6a52-4e9e-af51-df1e07121863%26rtc%3d24%26PRoleId%3d10", 600, 980, "NewWindow")',
        "https://pamspublic.science.energy.gov/WebPAMSExternal/Interface/Common/ViewPublicAbstract.aspx?rv=8fc352e1-6a52-4e9e-af51-df1e07121863&rtc=24&PRoleId=10"
    ),
    # Absolute path
    (
        "javascript:OpenPopupWithMenuBar('/WebPAMSExternal/Interface/Common/ViewPublicAbstract.aspx?rv=09952fe8-4e6c-445d-b2eb-e26111b957bb&rtc=24&PRoleId=10','600', '980', 'PopUp')",
        "https://pamspublic.science.energy.gov/WebPAMSExternal/Interface/Common/ViewPublicAbstract.aspx?rv=09952fe8-4e6c-445d-b2eb-e26111b957bb&rtc=24&PRoleId=10"
    ),
    # Should return None
    (
        "#",
        None
    ),
    (
        "",
        None
    ),
]

print("Testing URL extraction...")
print("=" * 80)

all_passed = True
for i, (input_str, expected) in enumerate(test_cases, 1):
    result = extract_url_from_onclick(input_str)
    passed = result == expected
    all_passed = all_passed and passed
    
    status = "✓ PASS" if passed else "✗ FAIL"
    print(f"\nTest {i}: {status}")
    print(f"Input: {input_str[:80]}...")
    print(f"Expected: {expected}")
    print(f"Got:      {result}")

print("\n" + "=" * 80)
if all_passed:
    print("✓ All tests passed!")
else:
    print("✗ Some tests failed!")

exit(0 if all_passed else 1)
