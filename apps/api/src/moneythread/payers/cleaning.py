# ACH deposits carry the payer's name, then " DES:" and the batch's description, ids and his name.
ACH_DESCRIPTION = " DES:"


def payer_key(bank_text: str) -> str:
    """Who sent the money, from what the bank wrote: the text before " DES:", spaces collapsed, upper case."""
    tidy = " ".join(bank_text.split()).upper()
    payer, _, _ = f" {tidy}".partition(ACH_DESCRIPTION)
    return payer.strip() or tidy
