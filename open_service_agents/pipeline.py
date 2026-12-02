"""Small sequential model calls with durable checkpoints instead of a free-form tool loop."""
import json
import re
from .models import artifact
from .providers import provider

CREATOR_DIRECTION = (
    ' Adapt to the supplied creator niche and audience; never assume the creator is educational or a study influencer. '
    'Gaming, food, fitness, music, photography, fashion, travel, comedy, business and other niches can need different tools. '
    'Use the creator\'s supplied methods, vocabulary, permitted examples and desired reader result. '
    'Do not invent a creator story or credentials. If those inputs are absent, state the gap rather than fill it with generic advice. '
    'Deliver the requested written format; do not pretend actual videos, music tracks, live sessions or software assets were produced.'
)

COMMERCIAL_DIRECTION = (
    ' For approved creator products, sW1TE creates a Whop digital storefront and hosted checkout in USD. '
    'There is no upfront creator fee. The proposed creator compensation is a 60% Whop affiliate commission '
    'on eligible sales attributed through that creator\'s affiliate code, with 40% retained by sW1TE before '
    'applicable fees, taxes, refunds, or other adjustments. This is not a guaranteed net-revenue split or '
    'automatic payout on unattributed sales; the creator must be eligible/enrolled and attribution must be confirmed. '
    'Never promise fixed earnings, tax handling, or a completed payout.'
)

STAGES = {
    "opportunity": "Find three concrete product opportunities from supplied evidence. Rank by explicit qualitative criteria, not invented profit probabilities. Select one hypothesis and describe a demand-validation experiment.",
    "creator": "Audit supplied creator content for niche, audience questions, voice and product fit. If no creators are supplied, output a sourcing brief and search queries, not invented people. Respect permission and ownership boundaries.",
    "transformation": "Create a before/after transformation map and a THREE-section outline with measurable reader exercises and acceptance checks. Match the requested format. Course/coaching formats are written curriculum/offer drafts, never pretend videos or sessions exist.",
    "chapter_1": "Write the first practical section of the chosen product: diagnose the reader's problem, explain fundamentals, give a worked example and a worksheet. Cite supplied evidence.",
    "chapter_2": "Write the second practical section: a concrete step-by-step implementation with worked example and an exercise. Continue the selected outline without repeating chapter one.",
    "chapter_3": "Write the final practical section: troubleshooting, a review checklist, a worksheet and next steps. Explain limitations. Do not fabricate specialist expertise.",
    "brand": "Propose an original product name, subtitle, tone and simple color/type direction. Never copy a creator's identity, logo or proprietary branding.",
    "storefront": "Write accurate sales-page copy for the actual drafted deliverable: problem, audience, contents, benefits, limitations, FAQs, a price hypothesis and refund-policy decisions. No fake testimonials or unsupported guarantees.",
    "outreach": "Write two short personalized partnership email variants for each supplied creator, referencing supplied audience evidence. Ask permission to share a sample. No invented relationship. With no creators, provide clearly labeled templates. Discuss $0 upfront and a proposed 60% Whop affiliate commission only for eligible sales attributed through the creator's valid affiliate code; never describe this as a guaranteed net split or payout. Terms are a discussion draft, not a binding agreement.",
    "launch": "Draft a simple funnel (useful free sample, product page, checkout, delivery) and a ten-story launch sequence. Add a feedback email and test plan tracking actual visits, sales and refunds. No fake urgency or fake social proof."
}


def stages(brief):
    count = brief.get('chapter_count', 3)
    if count == 3:
        return STAGES
    result = {k: STAGES[k] for k in ('opportunity', 'creator')}
    result['transformation'] = STAGES['transformation'].replace('THREE-section', f'{count}-section')
    for i in range(1, count + 1):
        result[f'chapter_{i}'] = f'Write section {i} of {count}, following its position in the selected outline. Include a concrete worked example, an actionable worksheet, and supplied-source citations. Avoid repeating earlier sections. ' + ('Finish with review and limitations.' if i == count else '')
    result.update({k: STAGES[k] for k in ('brand', 'storefront', 'outreach', 'launch')})
    return result


def run_one(store):
    job = store.claim()
    if not job:
        return None
    try:
        model = provider(job["provider"])
        b = json.loads(job["brief"])
        completed = store.job(job["id"])["artifacts"]
        for stage, instruction in stages(b).items():
            instruction += CREATOR_DIRECTION + COMMERCIAL_DIRECTION
            if stage in completed:
                continue
            # Keep bounded context; output is checkpointed per stage and reviewed before sale.
            context = {"brief": b, "previous": {k: {"title": v["title"], "body": v["body"][:6000 if k=='transformation' else 500]}
                for k, v in completed.items() if k in ("opportunity", "creator", "transformation")},
                'completed_section_titles': {k:v['title'] for k,v in completed.items() if k.startswith('chapter_')}}
            if stage.startswith('chapter_'):
                instruction += (' Honor brief.creative_brief: creator voice, signature method, intended reader outcome and exclusions. '
                    'Write a labelled Worked example with concrete completed inputs, actions and result, grounded in supplied sources; '
                    'write a labelled Worksheet containing actual reusable fillable fields, not a promise of a missing template. '
                    'Include a purposeful exercise unique to this chapter. '
                    'Return a learning object with outcome, exercise, steps (actions), checks (observable success criteria), '
                    'and concepts (specific ideas connected in this chapter). Steps must be actionable complete sentences; '
                    'checks must be observable pass/fail statements naming a reader output and its acceptance condition, not vague labels. These must describe the actual chapter, '
                    'not generic reflection questions. Mark any hypothetical examples as hypothetical.')
                # A fixed aggregate excerpt budget keeps long books from growing every request.
                recent_sections = sorted(((k, v) for k, v in completed.items() if k.startswith('chapter_')),
                                         key=lambda item: int(item[0].split('_')[1]))[-2:]
                context['completed_sections'] = {k: {'title': v['title'], 'excerpt': v['body'][:900]}
                    for k, v in recent_sections}
                instruction += ' Write ONLY this chapter, with its own section title, not a list of product ideas or an entire book. Do not repeat completed sections.'
            if stage in ('brand', 'storefront', 'outreach', 'launch'):
                context['product_sections'] = {k: {'title': v['title'], 'excerpt': v['body'][:400], 'citations': v['citations']}
                    for k, v in completed.items() if k.startswith('chapter_')}
            if stage == 'transformation' and b.get('selected_outline'):
                response = artifact(b['selected_outline'], {s['id'] for s in b['sources']})
            else:
                if b.get('selected_outline'):
                    instruction += ' The operator has selected brief.selected_outline; honor that product direction and do not choose a different one.'
                response = artifact(model.generate(stage, instruction, context), {s["id"] for s in b["sources"]})
            if stage.startswith('chapter_') and model.name != 'demo':
                normalized = re.sub(r'\W+', ' ', response['body']).lower().strip()
                if any(normalized == re.sub(r'\W+', ' ', value['body']).lower().strip()
                       for key, value in completed.items() if key.startswith('chapter_')):
                    raise ValueError('Generated chapter repeats an earlier section; it was not saved.')
            response.update({"provider": model.name, "model": model.model, "stage": stage})
            store.save_artifact(job, stage, response)
            completed[stage] = response
        store.finish(job)
    except Exception as exc:
        # Never persist credential-bearing provider response bodies or full HTTP errors.
        error = (str(exc) if isinstance(exc,ValueError) else 'Gemini generation failed; inspect provider usage before retrying.') if job['provider']=='gemini' else type(exc).__name__ + ': generation failed; inspect configuration or run a smaller brief'
        store.finish(job, error[:500])
        raise
    return job["id"]
