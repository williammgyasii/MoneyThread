"""The folder rules, read from each file's imports: an area keeps its stores to itself, and the layers point one way."""

import ast
from pathlib import Path

import pytest

PACKAGE = Path(__file__).parents[1] / "src" / "moneythread"
AREAS = ["accounts", "banks", "budgets", "categories", "coin", "health", "home", "meaning", "payers", "planning", "transactions"]

# Pure code any store may build its rows or queries from, and why. Adding a line is a design decision.
SHARED_EXPRESSIONS = {
    "payers.cleaning": "every row and stream is saved with who sent or took the money",
    "payers.naming": "every page calls a row or stream by the same name",
}

# Each place one area reads or writes another's tables, and why. Adding a line is a design decision.
CROSS_AREA_STORES = {
    ("accounts.ledger", "banks.bank_links_store"): "the accounts page lists each bank with its accounts",
    ("budgets.budgeting", "categories.categories_store"): "a budget is an amount on the reader's category",
    ("budgets.budgeting", "transactions.transactions_store"): "a month's budget reads the same totals as the Categories page",
    ("banks.syncing", "home.snapshots_store"): "a sync keeps today's balances for the net worth history",
    ("banks.syncing", "planning.liabilities_store"): "a sync writes the bank's bills",
    ("banks.syncing", "planning.recurring_store"): "a sync writes the bank's recurring payments",
    ("categories.picking", "transactions.transactions_store"): "the reader files a row in one of their categories",
    ("categories.refiling", "transactions.transactions_store"): "filing reads each row's Plaid codes and writes its category",
    ("categories.ruling", "transactions.transactions_store"): "the Rules list reads which rules matched the same rows",
    ("categories.summary", "transactions.transactions_store"): "a category, opened, adds up its rows by month and merchant",
    ("categories.totals", "transactions.transactions_store"): "the Categories page adds up the rows filed in each category",
    ("home.spending", "transactions.transactions_store"): "Home's spending card adds up the same totals as the Categories page",
    ("home.totals_store", "transactions.transactions_store"): "Home's money in and out leave out the same own transfers and deleted rows as Transactions",
    ("planning.marks_store", "transactions.transactions_store"): "what he marks as recurring is one of his rows, and its payments are rows with its name",
    ("planning.recurring_store", "transactions.transactions_store"): "a payment he deleted doesn't mark a recurring chip paid",
    ("payers.payers_store", "transactions.transactions_store"): "a payer is asked about from the same rows Transactions lists, own transfers left out",
    ("home.calendar", "planning.liabilities_store"): "the calendar shows when bills are due",
    ("home.dashboard", "accounts.accounts_store"): "net worth adds up the accounts' balances",
    ("home.net_worth_history", "accounts.accounts_store"): "the history walks back from today's balances",
    ("planning.liabilities_store", "banks.sync_store"): "Plaid's account ids are turned into ours",
    ("planning.recurring_store", "banks.sync_store"): "Plaid's account ids are turned into ours",
}


# Coin answers from the same functions the pages call, so its numbers match theirs. Adding a line is a design decision.
COIN_READS = {
    "budgets.budgeting": "the Budget page's month",
    "categories.listing": "a total is named by its category",
    "categories.totals": "the Categories page's totals",
    "meaning.finding": "the Transactions page's search by meaning",
    "meaning.routes": "search by meaning's model and index, when it's on",
    "planning.recurring": "the Recurring page's bills and income",
    "transactions.listing": "the Transactions page's rows and the money of every row under its filters",
    "transactions.query": "the Transactions page's filters, read from its address as the page reads them",
}


def module_name(path: Path) -> str:
    return ".".join(path.relative_to(PACKAGE).with_suffix("").parts)


def imported_modules(path: Path) -> set[str]:
    """Every moneythread module the file imports, without the `moneythread.` prefix."""
    found: set[str] = set()
    for node in ast.walk(ast.parse(path.read_text())):
        if isinstance(node, ast.ImportFrom) and node.module and node.module.startswith("moneythread."):
            parent = node.module.removeprefix("moneythread.")
            found.add(parent)
            # `from moneythread.banks import sync_store` names a module; `import account_ids_for_bank` doesn't.
            found.update(f"{parent}.{a.name}" for a in node.names if is_module(f"{parent}.{a.name}"))
        elif isinstance(node, ast.Import):
            found.update(a.name.removeprefix("moneythread.") for a in node.names if a.name.startswith("moneythread."))
    return found


def is_module(dotted: str) -> bool:
    return PACKAGE.joinpath(*dotted.split(".")).with_suffix(".py").is_file()


def area_files(*areas: str) -> list[Path]:
    return sorted(path for area in areas for path in (PACKAGE / area).rglob("*.py") if path.name != "__init__.py")


def is_store(module: str) -> bool:
    return module.endswith("_store")


def area_of(module: str) -> str:
    return module.split(".")[0]


@pytest.mark.parametrize("area", [*AREAS, "platform"])
def test_each_area_is_a_folder(area: str):
    assert (PACKAGE / area / "__init__.py").is_file()


def test_an_area_reaches_another_areas_store_only_where_listed():
    reaches = {
        (module_name(path), target)
        for path in area_files(*AREAS)
        for target in imported_modules(path)
        if is_store(target) and area_of(target) in AREAS and area_of(target) != area_of(module_name(path))
    }

    assert reaches - CROSS_AREA_STORES.keys() == set()


def test_every_listed_reach_is_still_used():
    used = {(module_name(path), target) for path in area_files(*AREAS) for target in imported_modules(path)}

    assert CROSS_AREA_STORES.keys() - used == set()


def test_platform_knows_no_area():
    for path in area_files("platform"):
        assert {area_of(target) for target in imported_modules(path)} & set(AREAS) == set(), module_name(path)


def test_models_and_stores_never_reach_up_to_routes_or_use_cases():
    for path in area_files(*AREAS, "platform"):
        name = module_name(path)
        if not (name.endswith(".models") or is_store(name)):
            continue
        for target in imported_modules(path):
            allowed = target.endswith(".models") or is_store(target) or target.startswith("platform.") or target in SHARED_EXPRESSIONS
            assert allowed, f"{name} imports {target}"


def test_only_routes_use_the_request_wiring():
    for path in area_files(*AREAS):
        if path.stem != "routes":
            assert "deps" not in imported_modules(path), module_name(path)


def test_coin_reads_other_areas_only_through_the_functions_their_pages_use():
    reaches = {
        target
        for path in area_files("coin")
        for target in imported_modules(path)
        if area_of(target) in AREAS and area_of(target) != "coin" and not target.endswith((".models", ".ports"))
    }

    assert reaches == COIN_READS.keys()
