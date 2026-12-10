"""R02 — extract data match the register on the check date."""

from app.rules.base import Context, Finding, Status, doc, evs
from app.validate.normalize import legal_status, norm_name


def check(ctx: Context) -> Finding:
    p, reg = ctx.profile, ctx.registry
    if reg is None:
        return Finding(Status.FAIL,
                       f"Код {p.edrpou.value or '—'} не знайдено в ЄДР ({ctx.registry_source}). Перевірте код вручну.",
                       f"Code {p.edrpou.value or '—'} not found in the register ({ctx.registry_source}). Check manually.",
                       evs(p.edrpou.evidence),
                       [doc("Підтвердження коду ЄДРПОУ (оригінал виписки)", "Confirmation of the EDRPOU code (original extract)")])
    diffs_uk, diffs_en, ev = [], [], []
    if p.full_name.present and norm_name(reg["full_name"]) != p.full_name.value:
        diffs_uk.append("найменування"); diffs_en.append("name"); ev.append(p.full_name.evidence)
    if p.status.present and legal_status(reg["status"]) != p.status.value:
        diffs_uk.append(f"стан (у реєстрі: {reg['status']})"); diffs_en.append(f"status (register: {reg['status']})")
        ev.append(p.status.evidence)
    if p.head and norm_name(reg.get("head")) != p.head.name:
        diffs_uk.append(f"керівник (у реєстрі: {reg.get('head')})"); diffs_en.append(f"director (register: {reg.get('head')})")
        ev.append(p.head.evidence)
    if p.address.present and norm_name(reg.get("address")) != norm_name(p.address.value):
        diffs_uk.append("адреса"); diffs_en.append("address"); ev.append(p.address.evidence)
    reg_kbv = {norm_name(n) for n in reg.get("kbv", [])}
    ext_kbv = {b.name for b in p.beneficiaries}
    if reg_kbv != ext_kbv:
        diffs_uk.append("склад КБВ"); diffs_en.append("UBO list")
    if diffs_uk:
        return Finding(Status.FAIL, "Розбіжності з ЄДР: " + "; ".join(diffs_uk) + ".",
                       "Mismatch with the register: " + "; ".join(diffs_en) + ".", evs(*ev),
                       [doc("Пояснення розбіжностей та актуальна виписка", "Explanation of discrepancies and a current extract")])
    return Finding(Status.PASS, f"Дані збігаються з ЄДР ({ctx.registry_source}).",
                   f"Data match the register ({ctx.registry_source}).", evs(p.edrpou.evidence))
