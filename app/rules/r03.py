"""R03 — the entity is not being terminated and is not bankrupt."""

from app.extract.schema import LegalStatus
from app.rules.base import Context, Finding, Status, evs, stop_action
from app.validate.normalize import is_absent


def check(ctx: Context) -> Finding:
    p = ctx.profile
    st = p.status
    if st.present and st.value in (LegalStatus.terminating, LegalStatus.terminated):
        label = {"terminating": ("в стані припинення", "in liquidation"), "terminated": ("припинено", "terminated")}[st.value.value]
        return Finding(Status.STOP, f"Стан юрособи: {label[0]}. Встановлення ділових відносин неможливе.",
                       f"Entity status: {label[1]}. Business relationship cannot be established.",
                       evs(st.evidence, p.termination_info.evidence), stop_actions=[stop_action(ctx, "terminated")])
    if p.termination_info.present and not is_absent(p.termination_info.value):
        return Finding(Status.STOP, "Є відомості про процес припинення.", "Termination proceedings recorded.",
                       evs(p.termination_info.evidence), stop_actions=[stop_action(ctx, "terminated")])
    if p.bankruptcy_info.present and not is_absent(p.bankruptcy_info.value):
        return Finding(Status.STOP, "Є відомості про банкрутство/санацію.", "Bankruptcy/rehabilitation recorded.",
                       evs(p.bankruptcy_info.evidence), stop_actions=[stop_action(ctx, "terminated")])
    if not st.present or st.value == LegalStatus.unknown:
        return Finding(Status.WARN, "Стан юрособи не визначено.", "Entity status could not be determined.", evs(st.evidence))
    return Finding(Status.PASS, "Зареєстровано; припинення і банкрутства немає.",
                   "Registered; no termination or bankruptcy.", evs(st.evidence, p.bankruptcy_info.evidence))
