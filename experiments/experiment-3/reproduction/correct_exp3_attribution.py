#!/usr/bin/env python3
"""Post-hoc deterministic attribution audit. Reads saved losses only; never fits models.
Usage: python correct_exp3_attribution.py --seeds-dir inputs --output-dir results
Requires: numpy, pandas, pyarrow, matplotlib. Inputs: SEED/SUMMARY/{Parquet,result,COMMIT}.
"""
import argparse, hashlib, json, math
from pathlib import Path
import numpy as np
import pandas as pd

SEEDS = [20261028,20261029,20261030,20261031,20261101,20261102,20261103,20261104,20261105,20261106]
HISTORICAL = {20261028:5520.893988317843,20261029:-50.85684671095646,20261031:-208.11092451122477,20261101:-11929.751256059975,20261104:898.4320674417058,20261106:7836.330775832807}
SUM_ATOL = 1e-8
METRIC_ATOL = 1e-12

def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def close(a,b,atol=SUM_ATOL):
    assert math.isclose(float(a),float(b),rel_tol=0,abs_tol=atol), (a,b,atol)

def partition(df):
    # Unicode code-point lexicographic ordering; observed IDs are lowercase ASCII hex.
    ranked=df.sort_values(['executions','workload_id'],ascending=[False,True],kind='mergesort').reset_index(drop=True)
    k=(len(ranked)+99)//100  # exact integer ceil(0.01 W)
    top,rest=ranked.iloc[:k],ranked.iloc[k:]
    loss=lambda frame: math.fsum((frame.m0_loss_sum-frame.m1_loss_sum).tolist())
    return ranked,k,loss(top),loss(rest),loss(ranked)

def run(seeds_dir, output_dir, permutations=100):
    seeds_dir,output_dir=Path(seeds_dir),Path(output_dir)
    output_dir.mkdir(parents=True,exist_ok=True)
    rows=[]; checks=[]; ids=[]; schemas={}
    for seed in SEEDS:
        base=seeds_dir/str(seed)/'SUMMARY'
        commit=json.loads((base/'COMMIT.json').read_text())
        assert commit['binding']['split_seed']==seed
        for name in ['result.json','validation_workload_loss_sums.parquet']:
            assert sha256(base/name)==commit['sha256'][name], (seed,name,'COMMIT mismatch')
        frozen=json.loads((base/'result.json').read_text())
        assert frozen['split_seed']==seed
        df=pd.read_parquet(base/'validation_workload_loss_sums.parquet')
        assert list(df.columns)==['workload_id','executions','m0_loss_sum','m1_loss_sum']
        assert not df.isna().any().any()
        assert df.workload_id.map(lambda x:isinstance(x,str)).all()
        assert df.workload_id.str.fullmatch('[0-9a-f]{32}').all()
        assert df.workload_id.is_unique
        assert pd.api.types.is_integer_dtype(df.executions) and (df.executions>0).all()
        assert np.isfinite(df[['m0_loss_sum','m1_loss_sum']].to_numpy()).all()
        assert (df[['m0_loss_sum','m1_loss_sum']]>=0).all().all()
        schemas[str(seed)]={c:str(t) for c,t in df.dtypes.items()}
        ranked,k,top,rest,total=partition(df)
        W=len(df);N=int(df.executions.sum());Ntop=int(ranked.iloc[:k].executions.sum())
        assert W==frozen['diagnostics']['counts']['validation']['workloads']
        assert N==frozen['diagnostics']['counts']['validation']['rows']
        assert Ntop+int(ranked.iloc[k:].executions.sum())==N
        close(top+rest,total)
        close(total,frozen['diagnostics']['error_concentration']['net_m0_minus_m1_loss_sum'])
        exec_delta=total/N
        equal_delta=math.fsum(((df.m0_loss_sum-df.m1_loss_sum)/df.executions).tolist())/W
        for role in ['m0','m1']:
            win=frozen['winners'][role]
            assert (win['rows'],win['workloads'])==(N,W)
            close(math.fsum(df[role+'_loss_sum'].tolist())/N,win['execution_logmae'],METRIC_ATOL)
            close(math.fsum((df[role+'_loss_sum']/df.executions).tolist())/W,win['equal_workload_logmae'],METRIC_ATOL)
        close(exec_delta,frozen['execution_logmae_m0_minus_m1'],METRIC_ATOL)
        close(equal_delta,frozen['equal_workload_logmae_m0_minus_m1'],METRIC_ATOL)
        close(Ntop/N,frozen['diagnostics']['concentration']['validation']['top1pct_execution_share'],METRIC_ATOL)
        for trial in range(permutations):
            perm,pk,pt,pr,pall=partition(df.sample(frac=1,random_state=trial))
            assert pk==k and perm.workload_id.tolist()==ranked.workload_id.tolist()
            assert (pt,pr,pall)==(top,rest,total)
        if seed in HISTORICAL:close(top,HISTORICAL[seed])
        cutoff=int(ranked.iloc[k-1].executions)
        tied=ranked[ranked.executions==cutoff]
        original=frozen['diagnostics']['error_concentration']['top1pct_by_execution_frequency_net_loss_difference']
        rows.append(dict(split_seed=seed,workloads=W,k=k,executions=N,top_executions=Ntop,rest_executions=N-Ntop,top_execution_share=Ntop/N,cutoff_execution_count=cutoff,cutoff_tied_workloads=len(tied),cutoff_tied_selected=int((ranked.iloc[:k].executions==cutoff).sum()),top_signed_loss=top,rest_signed_loss=rest,total_signed_loss=total,top_gain_contribution=top/N,remaining_gain_contribution=rest/N,execution_logmae_m0_minus_m1=exec_delta,equal_workload_logmae_m0_minus_m1=equal_delta,original_runner_top_signed_loss=original,correction_to_original_top=top-original,historical_deterministic_top=HISTORICAL.get(seed),conservation_residual=top+rest-total))
        ids.extend(dict(split_seed=seed,rank=i+1,workload_id=r.workload_id,executions=int(r.executions),signed_loss=float(r.m0_loss_sum-r.m1_loss_sum)) for i,r in ranked.iloc[:k].iterrows())
        checks.append(dict(split_seed=seed,commit_sha256='PASS',schema_and_ids='PASS',counts='PASS',conservation='PASS',frozen_logmae_both_models_both_weightings='PASS',permutation_trials=permutations,permutation_invariance='PASS',historical_six_seed='PASS' if seed in HISTORICAL else 'NOT_APPLICABLE'))
    result=pd.DataFrame(rows)
    result.to_csv(output_dir/'corrected_attribution.csv',index=False,float_format='%.17g')
    pd.DataFrame(ids).to_csv(output_dir/'selected_top_workloads.csv',index=False,float_format='%.17g')
    (output_dir/'verification.json').write_text(json.dumps(dict(status='PASS',sum_atol=SUM_ATOL,metric_atol=METRIC_ATOL,checks=checks,schemas=schemas),indent=2)+'\n')
    make_figure(result,output_dir)
    return result

def make_figure(result,output_dir):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    plt.rcParams.update({'font.size':10,'pdf.fonttype':42,'axes.spines.top':False,'axes.spines.right':False})
    fig,ax=plt.subplots(figsize=(9,6))
    y=np.arange(len(result))
    ax.barh(y-.17,result.top_gain_contribution,height=.30,color='#2166ac',label='Top 1% by workload frequency')
    ax.barh(y+.17,result.remaining_gain_contribution,height=.30,color='#d18b24',label='Remaining workloads')
    ax.scatter(result.execution_logmae_m0_minus_m1,y,color='#222222',marker='D',s=27,zorder=3,label='Total')
    ax.axvline(0,color='#777777',linewidth=.8)
    ax.set_yticks(y,[str(s) for s in result.split_seed]);ax.invert_yaxis()
    ax.set_xlabel('Contribution to execution-weighted LogMAE difference (M0 - M1)')
    ax.set_ylabel('Validation split seed')
    fig.text(.13,.95,'Figure 3. Deterministic workload-frequency loss attribution',fontsize=13,fontweight='bold')
    ax.grid(axis='x',alpha=.16);ax.set_axisbelow(True)
    ax.legend(loc='lower left',bbox_to_anchor=(0,1.005),ncol=3,frameon=False,fontsize=8)
    fig.text(.12,.035,'Positive values favor M1. Exactly ceil(0.01 W) workloads; ties: workload ID ascending.\nSelected, overlapping validation partitions; descriptive comparison, not independent replications.',fontsize=8)
    fig.subplots_adjust(left=.13,right=.97,top=.84,bottom=.17)
    fig.savefig(output_dir/'figure3_corrected.pdf')
    fig.savefig(output_dir/'figure3_corrected.png',dpi=300)
    plt.close(fig)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--seeds-dir',type=Path,required=True)
    p.add_argument('--output-dir',type=Path,required=True)
    p.add_argument('--permutations',type=int,default=100)
    a=p.parse_args()
    assert a.permutations>=1
    print(run(a.seeds_dir,a.output_dir,a.permutations).to_string(index=False))
