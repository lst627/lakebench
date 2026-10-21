import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from lakebench.comparison import score_review, summarize_cases


def main():
    parser = argparse.ArgumentParser(description='Score reviewed retained pilot evidence; never calls a player or judge API')
    parser.add_argument('--workspace', type=Path, required=True)
    parser.add_argument('--manifest', type=Path, required=True)
    parser.add_argument('--reviews', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    manifest = json.loads(args.manifest.read_text())
    reviews = json.loads(args.reviews.read_text())
    if set(reviews) != {case['id'] for case in manifest['cases']}:
        raise ValueError('Every assigned episode needs one explicit review, including genuine early stops')
    cases = [score_review(args.workspace, ROOT, case, reviews[case['id']]) for case in manifest['cases']]
    result = {'schema_version':1, 'created_at_utc':datetime.now(timezone.utc).isoformat(),
              'evaluation_id':manifest['id'], 'review_status':'provisional_assistant_visual_review_not_independent_adjudication',
              'cases':cases, **summarize_cases(cases,manifest['checkpoints']),
              'external_model_api_calls':0, 'all_semantic_process_dimensions_scored':False}
    with args.output.open('x') as output:
        json.dump(result,output,indent=2,allow_nan=False)
        output.write('\n')
    print(json.dumps({'episodes':len(cases),'decisions':sum(case['decisions'] for case in cases),
                      'image_hashes_verified':sum(case['verified_image_hashes'] for case in cases),
                      'output':str(args.output)},indent=2))


if __name__ == '__main__':
    main()
