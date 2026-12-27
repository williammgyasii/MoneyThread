import pytest

from moneythread.payers.cleaning import payer_key


def test_his_two_north_harbor_texts_give_one_key():
    one_bank = "NORTH HARBOR HEA"
    other_bank = "NORTH HARBOR HEA DES:PAYROLL ID:XXXXX5678 INDN:SAM ADDO CO ID:XXXXX1234 PPD"

    assert payer_key(one_bank) == payer_key(other_bank) == "NORTH HARBOR HEA"


@pytest.mark.parametrize(
    ("bank_text", "key"),
    [
        ("CEDARLAB INC", "CEDARLAB INC"),
        ("  Cedarlab   Inc  ", "CEDARLAB INC"),
        ("Uber 063015 SF**POOL**", "UBER 063015 SF**POOL**"),
    ],
)
def test_a_text_with_no_des_is_only_tidied(bank_text, key):
    assert payer_key(bank_text) == key


def test_when_nothing_comes_before_des_then_the_whole_text_is_the_key():
    assert payer_key(" DES:PAYROLL ID:1") == "DES:PAYROLL ID:1"
