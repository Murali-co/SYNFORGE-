"""Aggregate genuinely independent human accuracy annotations."""
import argparse
import pandas as pd


def summarize(filename):
    df = pd.read_csv(filename)
    required = {'mode', 'reviewer', 'correct_0_or_1'}
    missing = required.difference(df.columns)
    if missing:
        raise ValueError(f'Missing columns: {sorted(missing)}')
    checked = df.dropna(subset=['correct_0_or_1']).copy()
    if checked.empty:
        raise ValueError('No reviewed rows; accuracy cannot be estimated.')
    if not checked['correct_0_or_1'].isin([0,1]).all():
        raise ValueError('Accuracy entries must be 0 or 1.')
    return checked.groupby('mode')['correct_0_or_1'].agg(['mean','count']).rename(columns={'mean':'human_checked_accuracy','count':'reviewed_rows'})

if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('csv')
    args = p.parse_args()
    print(summarize(args.csv).to_string())
