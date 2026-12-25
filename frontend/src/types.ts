export type Value = string | number | boolean | null;
export interface Quality { rows:number; columns:number; missing:number; missing_pct:number; duplicates:number; completeness:number; numeric?:number; categorical?:number }
export interface Field {name:string;type:string;missing:number;missing_pct:number;unique:number;outliers:number;min?:Value;max?:Value;mean?:Value;median?:Value;std?:Value;top_values?:{value:string;count:number}[]}
export interface Insight {title:string;detail:string;action:string;evidence:string}
export interface Preview {columns:string[];rows:Value[][]}
export interface ChartSpec {title:string;traces:Record<string,unknown>[];x_label:string;y_label:string;note:string}
export interface Profile {summary:Quality;columns:Field[];correlations:{x:string;y:string;r:number}[];correlation_matrix:{labels:string[];values:Value[][]};insights:Insight[];preview:Preview;charts:ChartSpec[]}
export interface Session {session_id:string;filename:string;source:string;meta:{encoding:string;delimiter:string};profile:Profile;gemini_configured:boolean;expires_minutes:number}
export interface Candidate {id:string;source:string;operation:string;kind:string;label:string;status:'recommended'|'optional'|'excluded';reason:string;score:number|null;missing_pct:number;unique:number;leakage_warning:boolean}
export interface Options {drop_duplicates:boolean;fill_missing:boolean;clip_outliers:boolean;scale:boolean;encode:boolean}
export interface Plan {plan_id:string;mode:'business'|'ml';target:string|null;task:string|null;options:Options;split:{type:string;time_column?:string;boundary?:string};fit_rows:number;test_rows:number;eligible_rows:number;removed_rows:number;candidates:Candidate[];recommended:string[];warnings:string[]}
export interface Transform {feature:string;source:string;method:string;missing_before:number;imputed:number;clipped:number;output_columns:number}
export interface Result {result_id:string;mode:'business'|'ml';task:string|null;target:string|null;before:Quality;after:Quality;selected:number;output_columns:number;removed_rows:number;fit_rows:number;test_rows:number;split:{type:string};transforms:Transform[];preview:Preview;warnings:string[];overridden_exclusions:string[];target_distribution?:{label:string;count:number}[]}
export interface InsightResponse {local:Insight[];ai:Insight[];status:string;provider:string}

