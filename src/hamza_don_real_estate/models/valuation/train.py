"""Historical asking-price training with grouped validation and shared PKR output."""
import argparse
import json
import subprocess
import time
from datetime import datetime, timezone
from pathlib import Path
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer, TransformedTargetRegressor
from sklearn.ensemble import ExtraTreesRegressor, RandomForestRegressor
from sklearn.impute import SimpleImputer
from sklearn.metrics import mean_squared_error, r2_score
from sklearn.model_selection import GroupKFold, GroupShuffleSplit
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder
from hamza_don_real_estate.core.paths import PROJECT_ROOT
from hamza_don_real_estate.models.valuation.real_data import FEATURES, TARGET, read_listings, fingerprint
from hamza_don_real_estate.pipelines.artifacts import save_model_bundle

DATASET_PATH=PROJECT_ROOT/'data/incoming/property/Property.csv.zip'
SEED=20261214

def metrics(y,p):
    y,p=np.asarray(y),np.asarray(p)
    error=abs(y-p)
    return dict(count=len(y),mae_pkr=float(error.mean()),rmse_pkr=float(np.sqrt(mean_squared_error(y,p))),mape_percent=float((error/y).mean()*100),median_ape_percent=float(np.median(error/y)*100),wape_percent=float(error.sum()/y.sum()*100),within20_percent=float((error/y<=.2).mean()*100),r2_pkr=float(r2_score(y,p)) if len(y)>1 else None)

def pipeline(kind='forest',leaf=3):
    cats=['city','location','province_name','property_type']
    pre=ColumnTransformer([('category',OneHotEncoder(handle_unknown='ignore',min_frequency=5),cats),('numeric',SimpleImputer(strategy='median',keep_empty_features=True),[c for c in FEATURES if c not in cats])])
    klass=RandomForestRegressor if kind=='forest' else ExtraTreesRegressor
    estimator=klass(n_estimators=40,min_samples_leaf=leaf,max_features=.8,max_depth=24,n_jobs=1,random_state=SEED)
    return TransformedTargetRegressor(regressor=Pipeline([('preprocess',pre),('model',estimator)]),func=np.log1p,inverse_func=np.expm1)

def split(frame,groups):
    return next(GroupShuffleSplit(n_splits=1,test_size=.2,random_state=SEED).split(frame,groups=groups))

def spatial_groups(frame):
    lat_block=(frame.latitude*1000).astype(int)
    lon_block=(frame.longitude*1000).astype(int)
    return lat_block.astype(str)+':'+lon_block.astype(str)

def diagnostics(frame,prediction,destination):
    report=frame[['city','property_type',TARGET]].copy()
    report['predicted_pkr']=prediction
    report['absolute_error']=abs(report[TARGET]-prediction)
    report['relative_error_percent']=report.absolute_error/report[TARGET]*100
    report['price_band']=pd.cut(report[TARGET],[0,1e6,5e6,1e7,5e7,1e8,np.inf]).astype(str)
    for col,name in [('city','city_metrics'),('property_type','property_type_metrics'),('price_band','price_band_metrics')]:
        pd.DataFrame([dict(group=str(k),**metrics(v[TARGET],v.predicted_pkr)) for k,v in report.groupby(col)]).to_csv(destination/(name+'.csv'),index=False)
    pd.concat([report.nlargest(10,'absolute_error'),report.nlargest(10,'relative_error_percent')]).drop_duplicates().to_csv(destination/'worst_predictions.csv',index=False)
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    for name in ['residual_distribution','actual_vs_predicted']:
        fig,ax=plt.subplots()
        if name=='residual_distribution':
            ax.hist(report[TARGET]-prediction,bins=80); ax.set_xlabel('Actual minus predicted PKR')
        else:
            ax.scatter(report[TARGET],prediction,s=2,alpha=.2); ax.set_xscale('log'); ax.set_yscale('log'); ax.set_xlabel('Actual asking PKR'); ax.set_ylabel('Predicted asking PKR')
        fig.tight_layout(); fig.savefig(destination/(name+'.png')); plt.close(fig)

def train(path,version=None,max_rows=None,marla_sqft=225):
    commit=subprocess.check_output(['git','rev-parse','--short','HEAD'],cwd=PROJECT_ROOT,text=True).strip()
    version=version or datetime.now(timezone.utc).strftime('valuation-%Y%m%dT%H%M%S-')+commit
    if Path(version).name!=version or '/' in version or '\\' in version: raise ValueError('Unsafe version')
    destination=PROJECT_ROOT/'artifacts/reports/valuation'/version
    destination.mkdir(parents=True,exist_ok=False)
    frame,audit=read_listings(path,marla_sqft,output_dir=destination)
    if max_rows: frame=frame.sample(min(len(frame),max_rows),random_state=SEED).reset_index(drop=True)
    groups=fingerprint(frame); development,test=split(frame,groups)
    dev=frame.iloc[development]; fit,valid=split(dev,fingerprint(dev))
    comparison=[]
    for kind,leaf in [('forest',3),('extra',3),('forest',8)]:
        start=time.monotonic(); model=pipeline(kind,leaf).fit(dev.iloc[fit][FEATURES],dev.iloc[fit][TARGET])
        score=metrics(dev.iloc[valid][TARGET],model.predict(dev.iloc[valid][FEATURES]))
        comparison.append(dict(kind=kind,leaf=leaf,seconds=time.monotonic()-start,**score))
        print('Candidate',kind,leaf,score['mae_pkr'],flush=True)
    selected=min(comparison,key=lambda row:row['mae_pkr'])
    model=pipeline(selected['kind'],selected['leaf']).fit(dev[FEATURES],dev[TARGET])
    holdout=frame.iloc[test]; predicted=model.predict(holdout[FEATURES])
    evaluation={'group_holdout':metrics(holdout[TARGET],predicted),'baseline':metrics(holdout[TARGET],np.full(len(test),dev[TARGET].median())),'comparison':comparison}
    diagnostics(holdout,predicted,destination)
    for name,group in [('spatial_grid',spatial_groups(frame)),('locality',frame.city+'|'+frame.location),('city',frame.city)]:
        if name == 'spatial_grid':
            folds=[]
            for a,b in GroupKFold(n_splits=5).split(frame,groups=group):
                held=set(groups.iloc[b]); a=np.array([i for i in a if groups.iloc[i] not in held])
                fold_model=pipeline(selected['kind'],selected['leaf']).fit(frame.iloc[a][FEATURES],frame.iloc[a][TARGET])
                folds.append(metrics(frame.iloc[b][TARGET],fold_model.predict(frame.iloc[b][FEATURES])))
            evaluation[name]={'n_splits':5,'folds':folds,'mae_pkr':float(np.mean([item['mae_pkr'] for item in folds])),'r2_pkr':float(np.mean([item['r2_pkr'] for item in folds]))}
            print(name,evaluation[name]['mae_pkr'],flush=True)
            continue
        a,b=split(frame,group); held=set(groups.iloc[b]); a=np.array([i for i in a if groups.iloc[i] not in held])
        other=pipeline(selected['kind'],selected['leaf']).fit(frame.iloc[a][FEATURES],frame.iloc[a][TARGET])
        evaluation[name]=metrics(frame.iloc[b][TARGET],other.predict(frame.iloc[b][FEATURES]))
        print(name,evaluation[name]['mae_pkr'],flush=True)
    dates=pd.to_datetime(frame.date_added,format='%m-%d-%Y'); cutoff=dates.quantile(.8); later=dates>cutoff
    earlier=(dates<=cutoff)&~groups.isin(set(groups[later]))
    if earlier.sum()>30 and later.sum()>10:
        other=pipeline(selected['kind'],selected['leaf']).fit(frame.loc[earlier,FEATURES],frame.loc[earlier,TARGET])
        evaluation['temporal']=dict(cutoff=str(cutoff),train_rows=int(earlier.sum()),**metrics(frame.loc[later,TARGET],other.predict(frame.loc[later,FEATURES])))
    dev[FEATURES].to_csv(destination/'drift_reference.csv',index=False)
    counts=dev.property_type.value_counts().to_dict()
    extras=dict(bundle_schema=2,output_transform='identity',target_semantics='historical listing asking price PKR',training_data_sha256=audit['source_sha256'],dataset_audit=audit,evaluation=evaluation,git_commit=commit,type_counts=counts,supported_cities=sorted(dev.city.unique()),date_year_min=int(dev.date_year.min()),date_year_max=int(dev.date_year.max()),smoke_run=bool(max_rows),selected_estimator=selected,split='property fingerprint holdout with inner grouped validation and temporal fingerprint purge',spatial_group_formula='(latitude * 1000).astype(int), (longitude * 1000).astype(int)',limitations=['Historical 2018-2019 asking prices','Current market accuracy unverified','Source license unverified'])
    import importlib.metadata
    extras['dependencies']={k:importlib.metadata.version(k) for k in ['numpy','pandas','scikit-learn','joblib']}
    bundle=save_model_bundle(model,model_name='valuation',version=version,feature_names=FEATURES,target_column=TARGET,training_data=str(path),training_data_provenance='unverified_listing_export',metadata_extra=extras)
    result=dict(version=version,bundle=str(bundle),audit=audit,metrics=evaluation,smoke_run=bool(max_rows))
    (destination/'summary.json').write_text(json.dumps(result,indent=2),encoding='utf8')
    print(json.dumps(result,indent=2)); return result

def main():
    parser=argparse.ArgumentParser(); parser.add_argument('--input',required=True,type=Path)
    parser.add_argument('--version'); parser.add_argument('--max-rows',type=int); parser.add_argument('--marla-sqft',type=float,default=225)
    a=parser.parse_args(); train(a.input,a.version,a.max_rows,a.marla_sqft)

if __name__=='__main__': main()
