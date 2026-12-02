"""Isolated creator collaboration preview, with original authored QA material and no live accounts."""
import argparse
import json
import os
from pathlib import Path
import sys
import tempfile

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from open_service_agents import collaboration, exports, projects
from open_service_agents.pipeline import run_one
from open_service_agents.server import make_server
from open_service_agents.storage import Store


SAMPLES=[
    ('Frame & Field','A scene that cuts together','First-time filmmakers','studio','ocean','#204b67',
     [('Find the line','Draw a line between the two performers before placing a camera. This is the scene axis. Keep both viewpoints on one side for a straightforward dialogue cut. This is a starting convention, not a rule that forbids intentional disorientation.',
       'Draw two seated performers and their axis, then mark three camera positions.',['Draw the axis.','Place the cameras on one side.','Label each performer’s eyeline.'],['Both camera positions stay on one side.','The two eyelines face toward each other.'],['Scene axis','Camera position','Eyelines']),
      ('Make a match','Stage a hand movement that can continue across two shots. Record a little before and after the action. In this hypothetical example, a performer lifts a cup; the editor cuts during the lift, preserving the action rather than restarting it.',
       'Storyboard a cup lift across a wide shot and a close shot.',['Draw the start of the lift.','Mark the cut during motion.','Match the hand and cup positions.'],['The cup does not jump between frames.','Screen direction remains consistent.'],['Action continuity','Cut point','Handles']),
      ('Check the cut','Watch the two shots without sound first. Check hand position, gaze and the direction of movement. Then listen for abrupt room-tone changes. Make a note of any mismatch before deciding whether a pickup is necessary.',
       'Create a three-row continuity log for your two-shot sequence.',['Watch the cut silently.','Compare gaze and props.','Listen to the room tone.'],['Each mismatch has a timecode.','Each issue has a practical fix or an intentional reason.'],['Continuity log','Room tone','Pickup'])]),
    ('Kitchen Table','A pantry-first planning week','Home cooks reducing food waste','workshop','forest','#176653',
     [('See what you have','List what is already in your pantry before choosing meals. Separate ingredients that need using soon from stable items. Avoid assuming that an item is safe based on appearance alone; follow its storage and food-safety guidance.',
       'Make a pantry inventory with ingredient, quantity and use-soon columns.',['Check the pantry.','Record quantities.','Mark items needing attention.'],['Every planned ingredient has a known quantity.','Uncertain food safety is flagged for checking.'],['Inventory','Quantity','Use-soon list']),
      ('Connect the meals','Choose two meals that share an ingredient you already have. A hypothetical plan could use an existing bag of rice in two different meals. Write the preparation needed for each meal, rather than treating leftovers as automatically safe.',
       'Draft two meals around one ingredient in your inventory.',['Choose a shared ingredient.','Write two meal ideas.','List the missing items.'],['Both meals connect to the inventory.','Preparation and storage questions are recorded.'],['Shared ingredient','Meal plan','Shopping gaps']),
      ('Review the week','After trying the plan, note which ingredients remained and which meals changed. A small plan is useful evidence about your own routine. Do not infer a universal saving or nutrition outcome from one week.',
       'Compare your inventory at the start and end of the week.',['Record remaining items.','Note changed meals.','Choose one adjustment.'],['The adjustment follows an observed problem.','No unmeasured savings claim is made.'],['Remaining ingredients','Routine changes','Next adjustment'])]),
    ('Study Desk','Build your own revision loop','Students organizing a revision week','field-notes','violet','#624087',
     [('Start with a question','Choose one topic you need to explain. Write a question that requires an explanation rather than copying a definition. Use your actual course material to check what belongs in the answer.',
       'Write three explanation questions for one course topic.',['Choose one topic.','Draft three questions.','Check them against your notes.'],['Each question has a clear scope.','Each answer can be checked against course material.'],['Question design','Scope','Course evidence']),
      ('Try before checking','Close your notes and attempt one answer. Mark the parts you cannot explain. Then compare the attempt with your course material. This exercise records gaps; it does not diagnose ability or predict a grade.',
       'Attempt an answer, then annotate it using your course notes.',['Write without notes.','Mark uncertain passages.','Compare with the source.'],['Corrections identify the missing idea.','The original attempt remains visible.'],['Retrieval attempt','Knowledge gap','Correction']),
      ('Plan the return','Choose a time to revisit the questions you found difficult. Make the next session short enough to complete. Adjust the plan using your actual progress instead of a rigid productivity target.',
       'Build a three-entry return plan for your questions.',['Choose questions to revisit.','Assign realistic sessions.','Record what changed.'],['Every session has a specific question.','The plan can be adjusted after an attempt.'],['Return plan','Session scope','Progress record'])])]

EXAMPLES=[
    [('In a hypothetical scene, Ada sits on the left and Ben on the right. Draw the axis through their chairs. '
      'Place both cameras on the foreground side of that line. On your sketch, Ada looks right and Ben looks left. '
      'A camera moved across the line would need a deliberate transition; simply moving it is not the same plan.',
      'You can explain where both cameras sit relative to the performer axis.'),
     ('In this fictional cup lift, the wide shot ends with the cup halfway to the performer’s mouth. '
      'The close shot starts at approximately the same part of the lift, using the same hand. '
      'If the close shot restarts with the cup on the table, mark the mismatch rather than assuming the edit will hide it.',
      'You can identify a matching action phase across a wide shot and a close shot.'),
     ('A hypothetical log entry reads: 00:12, close shot, cup switches hands, inspect another take. '
      'A second reads: 00:18, cut to wide, room tone changes abruptly, compare the available ambience recording. '
      'Each entry states an observation and a possible next check; neither claims that the fix is already available.',
      'You have a continuity log that separates observed problems from proposed fixes.')],
    [('A hypothetical inventory has three rows: rice, one sealed bag, stable cupboard item; '
      'onions, two, inspect and plan soon; opened sauce, one jar, check its label and storage history before planning. '
      'The use-soon column is a planning aid. It does not replace a food-safety decision.',
      'You have a pantry inventory with quantities and items needing a separate check.'),
     ('For a hypothetical two-meal plan, rice is the shared pantry ingredient. Meal A is a rice bowl; '
      'Meal B is a different rice-based dish. The missing-items list records what each recipe actually needs. '
      'This example connects an inventory to a shopping decision without asserting nutrition or savings results.',
      'You can connect two meal ideas to a real inventory and identify shopping gaps.'),
     ('An example review says: two meals were planned, one was made, and an onion remained unused. '
      'The adjustment is to plan one meal first next week and decide how to use that onion after checking it. '
      'This is evidence about one routine, not a claim about what every household should buy.',
      'You have one planning adjustment supported by an observation from your week.')],
    [('For a hypothetical course process, a copied-definition question is “What is the process?” '
      'A more useful explanation question is “Which step comes first, and what would go wrong if I skipped it?” '
      'The worked revision gives the question a boundary and an answer that can be checked against course material.',
      'You have explanation questions with a clear scope and a source to check them against.'),
     ('In a hypothetical attempt, a student recalls the first two steps but cannot explain the check at the end. '
      'They keep the original answer, mark that gap, and add a correction from their own course notes. '
      'The result is an annotated attempt, not a polished answer that hides what was missing.',
      'You can show what your first attempt missed and where the correction came from.'),
     ('An example return plan lists Monday: explain question one; Wednesday: revisit the uncertain step; '
      'Friday: compare a fresh attempt with the original. Each session has one concrete task. '
      'If a session is missed, move or shrink the task rather than recording it as completed.',
      'You have a small return plan with a specific question for every session.')]]


def seed(store,out=None):
    records=[]
    for index,(name,title,audience,layout,palette,accent,chapters) in enumerate(SAMPLES):
        p=projects.save(store,{'name':name,'profile_url':f'https://example.com/original-qa-{index}',
            'product_title':title,'audience':audience,'problem':'Turn this specific creator method into a practical reader exercise.',
            'status':'agreed','agreement_notes':'Synthetic agreement record for isolated testing only.',
            'notes':'Private operator fixture — must never appear in the creator workspace.',
            'design':{'palette':palette,'layout':layout,'accent':accent,'creator_label':name},
            'creative_brief':{'voice':'Calm, precise and practical','outcome':chapters[-1][2],
                'signature':chapters[0][0],'visual_direction':'Useful diagrams and clear page hierarchy','avoid':'Invented results and generic filler'}})
        p=projects.source(store,{'project_id':p['id'],'version':p['version'],'title':'Original QA teaching notes',
            'url':p['profile_url'],'text':'\n\n'.join(body+'\n'+EXAMPLES[index][n][0] for n,(_,body,*_) in enumerate(chapters)),
            'kind':'notes','rights':'owned'})
        jid=projects.generate(store,{'id':p['id'],'version':p['version'],'provider':'demo'})['id'];run_one(store)
        with store.connect() as db:
            for n,(heading,body,exercise,steps,checks,concepts) in enumerate(chapters,1):
                example,outcome=EXAMPLES[index][n-1]
                artifact={'title':heading,'body':body+'\n\n### Worked example\n'+example+'\n\n### Exercise\n'+exercise+'\n\n### Check the result\n'+'\n'.join('- '+s for s in checks),
                    'citations':['S1'],'learning':{'outcome':outcome,'exercise':exercise,'steps':steps,'checks':checks,'concepts':concepts},
                    'stage':f'chapter_{n}','provider':'authored-qa','model':'original-authored-fixture'}
                db.execute('UPDATE artifacts SET content=? WHERE job_id=? AND stage=?',(json.dumps(artifact),jid,f'chapter_{n}'))
            intro={'title':'A useful starting point','body':'This original authored QA sample demonstrates the product design and collaboration workflow. It is not a verified commercial product.\n\nRead one lesson, complete its assignment, and check the actual result.','citations':['S1']}
            db.execute("UPDATE artifacts SET content=? WHERE job_id=? AND stage='transformation'",(json.dumps(intro),jid))
        p=projects.get(store,p['id']);invitation=collaboration.invite(store,{'project_id':p['id'],'version':p['version']})
        if out:
            target=out/palette;target.mkdir(parents=True,exist_ok=True)
            import io,zipfile
            content=exports.bundle(store.job(jid));(target/'product-pack.zip').write_bytes(content)
            with zipfile.ZipFile(io.BytesIO(content)) as archive:archive.extractall(target)
        records.append({'project_id':p['id'],'job_id':jid,'token':invitation['token']})
    return records


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--port',type=int,default=8796);parser.add_argument('--output',type=Path,default=Path('.local/upgrade-qa'))
    args=parser.parse_args();args.output.mkdir(parents=True,exist_ok=True)
    for key in tuple(os.environ):
        if key.startswith(('OSA_','RAZORPAY_')) or key=='BRAVE_API_KEY':os.environ.pop(key,None)
    os.environ.update({'OSA_API_TOKEN':'creator-preview-only-token-000000000000000000','OSA_MAIL_ENABLED':'false',
        'OSA_IMAP_ENABLED':'false','OSA_LIVE_PAYMENTS':'false','OSA_PAYMENT_MODE':'test','OSA_PUBLIC_URL':f'http://127.0.0.1:{args.port}'})
    with tempfile.TemporaryDirectory(prefix='osa-upgrade-preview-') as root:
        store=Store(root);records=seed(store,args.output)
        (args.output/'fixture-access.json').write_text(json.dumps(records),encoding='utf-8')
        print(f'Isolated preview ready on port {args.port}; original authored fixtures, no live accounts.',flush=True)
        make_server(store,port=args.port,preview=True).serve_forever()


if __name__=='__main__':main()
