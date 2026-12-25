CSS = '''
body:has(.question-opening) main{max-width:1440px;padding:20px 24px 48px;container-type:inline-size;container-name:page}
body:has(.question-opening) .page-nav{position:static;border:0}
body:has(.question-opening) .page-nav-inner{max-width:1440px;padding:0;display:flex;justify-content:flex-end;flex-wrap:wrap}
body:has(.question-opening) .page-nav-title,body:has(.question-opening) .page-nav-status{display:none}
body:has(.question-opening) .page-nav a{min-height:44px;min-width:44px;box-sizing:border-box}
body:has(.question-opening) #top h1{font-size:28px;line-height:1.25;font-weight:650;margin:0}
body:has(.question-opening) .page-head{display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:0 16px;margin-bottom:16px}
.question-opening,.question-opening *{box-sizing:border-box;overflow-wrap:anywhere}
.question-opening{container-type:normal}
.question-opening p{margin:0}
.question-opening .decision-panels{margin:0}
.question-opening .question-layout{display:grid;grid-template-columns:minmax(0,1fr);gap:12px;margin-bottom:24px}
.question-opening .stage-aside{min-width:0}
.question-opening .stage-aside>*+*{margin-top:12px}
.question-opening .exec-decision{display:block;min-width:0;border:0;padding:0}
.question-opening .exec-decision::before{display:none}
.question-opening .exec-decision>h2{font-size:24px;line-height:1.4;font-weight:650;margin:0 0 16px}
.question-opening .question-meta{font-size:13px;color:var(--muted);margin-bottom:8px}
.question-opening .question-meta span{color:var(--warn)}
.question-opening .exec-decision>.m,.question-opening .opinion-body p{font-size:13px}
.question-opening .question-context{font-size:14px;line-height:20px;color:var(--warn);margin:-8px 0 12px}
.question-opening .map-assumption{font-size:14px;line-height:20px;color:var(--muted);margin:0 0 12px}
.question-opening .flow-task+.flow-task{margin-top:8px}
.question-opening .flow-task-name{font-size:13px;font-weight:650;line-height:20px;margin-bottom:4px}
.question-opening .flow-pair{display:flex;align-items:stretch;flex-wrap:wrap;gap:4px 0}
.question-opening .flow-box{flex:1 1 140px;min-width:0}
.question-opening .flow-card{height:100%;border:1px solid var(--control-edge);border-radius:5px;padding:4px 8px;background:var(--band)}
.question-opening .flow-card.current{background:var(--selected)}
.question-opening .flow-card strong{display:block;font-size:16px;line-height:24px;font-weight:650}
.question-opening .flow-card.current strong{font-size:20px}
.question-opening .flow-card small,.question-opening .flow-card p{display:block;font-size:13px;line-height:18px;color:var(--muted)}
.question-opening .flow-card.waiting{border-style:dashed;background:var(--bg)}
.question-opening .flow-gap{display:flex;align-items:center;justify-content:center;flex:0 0 24px}
.question-opening .flow-edge{display:inline-flex;align-items:center;justify-content:center;color:var(--accent);font-size:24px}
.question-opening .flow-connection{font-size:13px}
.question-opening .flow-dependency{display:block;border-left:1px dashed var(--control-edge);padding-left:8px;min-height:24px;font-size:13px;line-height:16px;color:var(--muted)}
.question-opening .flow-box:has(.flow-dependency) .flow-card{height:auto}
.question-opening .whole-map{position:relative;min-width:0}
.question-opening .whole-map h2{font-size:16px;line-height:24px;margin:0 0 4px}
.question-opening .map-heading{position:relative;display:block}
.question-opening .map-toggle{display:none}
.question-opening .map-conditions,.question-opening .map-remainder{font-size:13px;line-height:20px;color:var(--muted)}
.question-opening .map-conditions{margin-bottom:8px}
.question-opening .map-remainder{margin-top:8px}
.question-opening .map-key{display:flex;flex-wrap:wrap;gap:4px 12px;list-style:none;padding:0;margin:0 0 8px;font-size:13px;line-height:20px}
.question-opening .map-key li{display:flex;align-items:center;gap:4px;white-space:nowrap}
.question-opening .key-symbol{display:inline-block;width:16px;height:16px;flex:none}
.question-opening .key-symbol.ready,.question-opening .step-cell[data-state="ready"]{background:var(--accent);border:1px solid var(--accent)}
.question-opening .key-symbol.this,.question-opening .step-cell[data-state="this"]{background:var(--bg);border:3px solid var(--accent)}
.question-opening .key-symbol.other,.question-opening .step-cell[data-state="other"]{border:1px dashed var(--control-edge);background:repeating-linear-gradient(135deg,var(--bg) 0 4px,var(--control-edge) 4px 5px,var(--bg) 5px 8px)}
.question-opening .task-bars{display:grid;gap:4px}
.question-opening .task-row{display:grid;grid-template-columns:128px 56px minmax(0,1fr);gap:4px 8px;align-items:center;min-width:0}
.question-opening .name-136>.task-row{grid-template-columns:136px 56px minmax(0,1fr)}
.question-opening .name-144>.task-row{grid-template-columns:144px 56px minmax(0,1fr)}
.question-opening .name-152>.task-row{grid-template-columns:152px 56px minmax(0,1fr)}
.question-opening .name-160>.task-row{grid-template-columns:160px 56px minmax(0,1fr)}
.question-opening .name-168>.task-row{grid-template-columns:168px 56px minmax(0,1fr)}
.question-opening .name-176>.task-row{grid-template-columns:176px 56px minmax(0,1fr)}
.question-opening .name-184>.task-row{grid-template-columns:184px 56px minmax(0,1fr)}
.question-opening .name-192>.task-row{grid-template-columns:192px 56px minmax(0,1fr)}
.question-opening .name-200>.task-row{grid-template-columns:200px 56px minmax(0,1fr)}
.question-opening .task-label,.question-opening .task-summary{font-size:13px;line-height:18px}
.question-opening .task-label{display:flex;align-items:baseline;gap:0 8px}
.question-opening .task-name{min-width:0;word-break:keep-all}
.question-opening .is-current>.task-label{font-weight:650;color:var(--accent)}
.question-opening .current-tag{display:block;white-space:nowrap;flex:none;font-size:13px;color:var(--muted)}
.question-opening .task-bar{display:flex;flex-wrap:wrap;gap:4px;min-width:0}
.question-opening .step-cell{display:block;flex:0 0 16px;width:16px;min-width:16px;max-width:16px;height:16px}
.question-opening .current-steps{grid-column:1/-1;display:flex;flex-wrap:wrap;gap:0 12px;list-style:none;margin:0;padding:0 0 4px;font-size:13px;line-height:18px}
.question-opening .map-details{margin-top:8px}
.question-opening .waiting-steps{margin-top:8px}
.question-opening .waiting-steps[open]>summary{margin-bottom:8px}
.question-opening .current-step-details{margin-top:4px}
.question-opening .current-step-details[open]>.current-steps{padding:8px 0}
.question-opening .other-tasks[open]>.task-bars{padding-top:8px}
.question-opening summary{min-height:44px;padding:12px;border:1px solid var(--control-edge);border-radius:5px;font-size:14px;line-height:20px}
.question-opening summary:hover{background:var(--selected)}
.question-opening .detail-body{padding:16px 4px;font-size:14px}
.question-opening .detail-body h3{font-size:18px;line-height:24px;margin:16px 0 8px}
.question-opening .detail-body p+p{margin-top:8px}
.question-opening .map-details ul{list-style:none;padding:0}
.question-opening .map-details li{font-size:13px;line-height:20px;margin-top:4px}
.question-opening .map-details h3{font-size:16px}
.question-opening .choices{border:0;padding:0;margin:0;min-width:0}
.question-opening .opts{list-style:none;padding:0;margin:0}
.question-opening .choice-grid{display:grid;grid-template-columns:minmax(0,1fr);gap:12px}
.question-opening .exec-decision .opts>li:has(>.answer-choice){padding:0;position:relative;margin:0;min-height:48px}
.question-opening .exec-decision .opts>li:has(>.answer-choice input:checked){padding:0}
.question-opening .exec-decision .answer-choice{display:grid;grid-template-columns:20px minmax(0,1fr);gap:0 8px;padding:12px;min-height:46px;position:relative;line-height:24px}
.question-opening .exec-decision li:has(input:checked)>.answer-choice{padding:10px;min-height:44px}
.question-opening .answer-choice>input{position:absolute;inset:0;width:100%;height:100%;margin:0;opacity:0;cursor:pointer}
.question-opening .answer-choice::before{content:"";grid-column:1;grid-row:1;align-self:center;width:20px;height:20px;border:1px solid var(--control-edge);border-radius:50%;background:var(--bg)}
.question-opening .answer-choice:has(input:checked)::before{background:var(--accent);box-shadow:inset 0 0 0 4px var(--bg)}
.question-opening .choice-head{grid-column:2;grid-row:1;display:flex;flex-wrap:wrap;gap:8px;font-size:14px;font-weight:400;line-height:20px}
.question-opening .answer-choice>strong{grid-column:2;font-size:16px;font-weight:650;line-height:24px;margin:4px 0 8px}
.question-opening .chosen{visibility:hidden;font-size:13px;color:var(--accent);font-weight:650}
.question-opening .answer-choice:has(input:checked) .chosen{visibility:visible}
.question-opening .answer-choice:focus-within,.question-opening .opinion-toggle:focus-within{outline:2px solid var(--focus);outline-offset:3px}
.question-opening .effect-row{grid-column:2;display:grid;grid-template-columns:112px minmax(0,1fr);gap:8px;font-size:14px;font-weight:400;line-height:20px}
.question-opening .effect-row+.effect-row{margin-top:4px}
.question-opening .effect-row b{font-size:13px;font-weight:400;color:var(--muted)}
.question-opening .effect-specific{margin-top:8px;padding-top:4px;border-top:1px solid var(--guide)}
.question-opening .option-outcome{grid-column:2;font-size:14px;font-weight:400;line-height:20px}
.question-opening .option-outcome dl{display:block;margin:4px 0 0}
.question-opening .option-outcome dl>div{display:grid;grid-template-columns:112px minmax(0,1fr);gap:8px;margin-top:4px}
.question-opening .option-outcome dt{font-size:13px;color:var(--muted)}
.question-opening .option-outcome dd{margin:0}
.question-opening .none-options{margin-top:12px}
.question-opening .shared-impact{font-size:13px;line-height:20px;color:var(--muted);margin-top:8px}
.question-opening .none-options .answer-choice{display:flex;align-items:center;font-size:14px;font-weight:400}
.question-opening .opinion{margin-top:12px}
.question-opening .opinion-toggle{display:flex;gap:8px;align-items:center;position:relative;border:1px solid var(--control-edge);border-radius:5px;padding:12px;min-height:48px;font-size:14px}
.question-opening .opinion-toggle input{position:absolute;inset:0;opacity:0;width:100%;height:100%;margin:0;cursor:pointer}
.question-opening .opinion-toggle::before{content:"▸";color:var(--accent)}
.question-opening .opinion-body{display:none;margin-top:8px;font-size:14px}
.question-opening .opinion:has(input:checked) .opinion-body,.question-opening article:has(.none-options input:checked) .opinion-body{display:block}
.question-opening article:has(.none-options input:checked) .opinion-toggle{display:none}
.question-opening .none-guide{display:none}
.question-opening article:has(.none-options input:checked) .none-guide{display:block}
.question-opening .opinion textarea{min-height:112px;resize:vertical;font-size:16px;border-radius:5px}
.question-opening .supporting{margin-top:16px}
.question-opening .supporting a{display:inline-flex;align-items:center;min-height:44px}
.question-opening .round-controls{min-width:0}
.question-opening .round-nav{margin:16px 0;gap:8px}
.question-opening .round-nav button,.question-opening .answer-actions button{border-radius:5px;max-width:100%;white-space:normal}
.question-opening #round-next,.question-opening #round-export{background:var(--selected);color:var(--accent);font-weight:650}
.question-opening .question-tabs{display:flex;justify-content:flex-start;gap:8px}
.question-opening .question-tabs label{max-width:none;min-height:44px;min-width:44px;justify-content:center;border:1px solid var(--control-edge);border-radius:5px}
.question-opening .answer-export{font-size:13px;padding:12px 0;margin:12px 0}
.question-opening .answer-export p{margin:8px 0}
.question-opening .answer-export h2{font-size:18px;margin:16px 0 8px}
.question-opening .answer-actions{gap:8px;margin:12px 0;font-size:14px}
.question-opening .opening-archive{grid-column:1/-1;margin-top:20px}
.question-opening .opening-archive .brief-risk,.question-opening .opening-archive .warning-text{display:inline}
.answers-enabled .question-opening{display:grid;grid-template-columns:minmax(0,1fr);gap:0}
.answers-enabled .question-opening>.decision-panels{display:contents}
.answers-enabled .question-opening .question-layout{display:none}
@container page (min-width:960px){
 .answers-enabled .question-opening{grid-template-columns:minmax(0,480px) minmax(0,1fr);column-gap:28px;align-items:start}
 .question-opening .question-layout{grid-template-columns:minmax(0,480px) minmax(0,1fr);gap:28px}
 .question-opening .stage-aside{grid-column:1;grid-row:1 / span 2;border-right:1px solid var(--guide);padding-right:16px}
 .question-opening .exec-decision{grid-column:2;grid-row:1}
 .question-opening .round-controls{grid-column:2;grid-row:2}
 .question-opening .task-row{grid-template-columns:128px 56px minmax(0,1fr)}
}
@container page (min-width:1160px){
 .answers-enabled .question-opening,.question-opening .question-layout{grid-template-columns:minmax(0,520px) minmax(0,1fr)}
}
.question-opening .task-row.is-stacked{grid-template-columns:minmax(196px,2fr) minmax(0,3fr)}
.question-opening .is-stacked>.task-label{grid-column:1/-1}
@container page (max-width:519px){
 .question-opening .task-bars:not(.name-128)>.task-row{grid-template-columns:minmax(196px,2fr) minmax(0,3fr)}
 .question-opening .task-bars:not(.name-128)>.task-row>.task-label{grid-column:1/-1}
}
@container page (max-width:959px){
 .question-opening .map-heading{display:flex;gap:8px;align-items:center;min-height:48px;padding:8px;border:1px solid var(--control-edge);border-radius:5px;cursor:pointer}
 .question-opening .map-heading::before{content:"▸";color:var(--accent)}
 .question-opening .map-toggle{display:block;position:absolute;inset:0;width:100%;height:100%;margin:0;opacity:0;cursor:pointer}
 .question-opening .map-heading:focus-within{outline:2px solid var(--focus);outline-offset:3px}
 .question-opening .map-content{display:none;padding-top:8px}
 .question-opening .whole-map:has(.map-toggle:checked) .map-content{display:block}
 .question-opening .flow-card.current strong{font-size:18px}
 .question-opening .stage-aside{margin-bottom:12px}
}
@media(max-width:600px){
 body:has(.question-opening) main{padding:16px 12px 32px}
 body:has(.question-opening) #top h1{font-size:24px}
 .question-opening .exec-decision>h2{font-size:22px}
 .question-opening .answer-choice>strong,.question-opening .effect-row,.question-opening .option-outcome{grid-column:1/-1}
 .question-opening .effect-row,.question-opening .option-outcome dl>div{display:block}
 .question-opening .effect-row b,.question-opening .effect-row .value{display:block}
 .question-opening .flow-box{flex-basis:110px}
}
@media print{
 .answers-enabled .question-opening{display:block}
 .answers-enabled .question-opening .question-layout{display:block!important;break-before:auto;margin-bottom:24px}
 .question-opening .stage-aside{border:0;padding:0}
 .question-opening .map-content,.question-opening .opinion-body{display:block}
 .question-opening .round-nav,.question-opening .question-tabs,.question-opening .map-toggle{display:none!important}
 .question-opening .flow-card,.question-opening .task-row,.question-opening .opts>li{break-inside:avoid}
}
'''
