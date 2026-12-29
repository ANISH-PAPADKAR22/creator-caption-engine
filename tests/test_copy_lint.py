from app.copy_lint import lint_copy


def test_superlative_flagged_in_caption():
    flags = lint_copy({"caption": "The ultimate phone for you."})
    assert any(f["phrase"].lower() == "ultimate" for f in flags)


def test_hyphenated_free_is_not_flagged():
    assert lint_copy({"caption": "A hands-free, royalty-free sound kit."}) == []


def test_cta_delivery_promise_flagged():
    flags = lint_copy({"cta": "Comment EDGE and we'll send the specs to your DMs"})
    assert "cta_delivery" in {f["reason"] for f in flags}


def test_hashtags_are_not_linted():
    assert lint_copy({"hashtags": ["#BestPhone"]}) == []