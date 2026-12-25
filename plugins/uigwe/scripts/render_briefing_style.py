"""Hairline palette and line work for the self-contained contract page."""

CSS = """
:root{color-scheme:dark;--bg:#000000;--fg:#f7f6fb;--muted:#bcb8ce;--line:#77718d;
 --guide:#575268;--band:#12101a;--out:#0c0a12;--accent:#cdbbff;--focus:#decfff;
 --warn:#dec18e;--risk:#f4aaa6;--selected:#211a34;--hair:1px;--depth:6px;--rail:4px;
 --wire-front:var(--line);--wire-back:var(--guide)}
@media (prefers-color-scheme:light){:root{color-scheme:light;--bg:#f8f7fc;--fg:#252338;
 --muted:#5b576e;--line:#c7c2d7;--guide:#d4cfe1;--band:#eeebf5;--out:#f1eef7;
 --accent:#574187;--focus:#574187;--warn:#774c13;--risk:#973d3b;--selected:#ebe5f5;
 --wire-front:#8c849f;--wire-back:#a49bb6}}
@media (min-resolution:2dppx){:root{--hair:.5px}}
html{scroll-padding-block-start:40px}
main{max-width:1392px;padding:6px clamp(18px,5.6vw,90px) 24px}
a{color:inherit;text-underline-offset:.2em;text-decoration-thickness:var(--hair)}
a:focus-visible,summary:focus-visible{outline:1px solid var(--focus);outline-offset:3px}
label,summary{cursor:pointer}
.visually-hidden{position:absolute;width:1px;height:1px;margin:-1px;padding:0;border:0;
 overflow:hidden;clip-path:inset(50%);white-space:nowrap}
.page-nav{position:sticky;inset-block-start:0;z-index:3;background:var(--bg);border-block-end:var(--hair) solid var(--guide)}
.page-nav-inner{display:grid;grid-template-columns:minmax(0,1fr) repeat(5,auto);align-items:center;
 max-width:1392px;margin-inline:auto;padding-inline:clamp(18px,5.6vw,90px);gap:0 10px;font-size:13px;white-space:nowrap}
.page-nav-title{min-width:0;overflow:hidden;text-overflow:ellipsis;font-weight:650}
.page-nav-status{color:var(--muted);font-variant-numeric:tabular-nums}
.page-nav a{display:grid;place-items:center;min-height:32px;padding-inline:4px;text-decoration:none}
.page-nav a:hover{text-decoration:underline}
#top{position:relative}
#top h1{font-size:clamp(28px,3.3vw,46px);font-weight:630;letter-spacing:-.038em;line-height:1.24}
.exec-intro{position:relative;padding-block:7px 11px}
.exec-summary{font-size:16px}
.exec-users,.round-continuity{font-size:14px;margin-block:12px}
.round-continuity ul{padding-inline-start:20px}
.brief-jumps{font-size:13px;color:var(--muted)}
.exec-users b,.brief-ready strong{color:var(--fg);font-weight:650}
.round-continuity{font-size:14px;margin-block:12px}
.round-continuity ul{padding-inline-start:20px}
.brief-jumps{display:flex;align-items:baseline;flex-wrap:wrap;gap:0 16px}
.brief-ready{min-height:28px;align-content:center}
.brief-tasks>summary{min-height:28px;align-content:center}
.brief-tasks ul,.role-index ul{margin-block:0 6px}
.brief-warnings{padding:7px 0;margin:0 0 12px;list-style:none;border-block:var(--hair) solid var(--guide);
 color:var(--muted);font-size:13px}
.brief-risk,.brief-mobile-risk>summary{color:var(--risk);font-weight:650}
.brief-mobile-risk{display:none}
.brief-warnings label{color:var(--accent);text-decoration:underline;text-underline-offset:.2em}
.exec-flow,.decision-index,.decision-panels,.flow-step{min-width:0}
.exec h2{font-size:17px;letter-spacing:-.02em;border:0;margin:0;padding:0}
.exec-flow{margin-block:14px 6px}
.flow-head,.decision-index{display:flex;align-items:center;justify-content:space-between;gap:5px 16px;flex-wrap:wrap}
.flow-head h2 a{text-decoration:none}
.flow-head h2 a:hover{text-decoration:underline}
.mode-tabs,.question-tabs{display:flex;flex-wrap:wrap;min-width:0}
.mode-tabs label,.question-tabs label{display:flex;gap:6px;align-items:center;padding:5px 10px;
 min-height:34px;color:var(--muted);font-size:13px}
.mode-tabs label:hover,.question-tabs label:hover{color:var(--fg)}
#mode-flow:checked ~ .flow-head label[for="mode-flow"],
#mode-screens:checked ~ .flow-head label[for="mode-screens"],
#mode-scenes:checked ~ .flow-head label[for="mode-scenes"]{color:var(--fg);font-weight:650;
 border-bottom:var(--hair) solid var(--wire-front)}
#mode-flow:focus-visible ~ .flow-head label[for="mode-flow"],
#mode-screens:focus-visible ~ .flow-head label[for="mode-screens"],
#mode-scenes:focus-visible ~ .flow-head label[for="mode-scenes"]{outline:1px solid var(--focus);outline-offset:-2px}
.view-panel,.exec-decision{display:none}
#mode-flow:checked ~ #view-flow,#mode-screens:checked ~ #view-screens,#mode-scenes:checked ~ #view-scenes{display:block}
.flow-strip{display:grid;grid-template-columns:repeat(var(--stages),minmax(min-content,1fr));
 margin:7px 0 0;padding:0;list-style:none;position:relative}
.flow-strip::after{content:"";width:8px;height:8px;position:absolute;right:0;bottom:18px;
 border:solid var(--wire-front);border-width:var(--hair) var(--hair) 0 0;transform:rotate(45deg)}
.flow-step{min-width:min-content;display:flex;flex-direction:column;justify-content:end;text-align:center;overflow-wrap:anywhere}
.flow-role{font-size:12px;color:var(--muted)}
.flow-step strong{font-size:14px;font-weight:630;padding-inline:3px}
.flow-point{height:44px;position:relative;display:flex;justify-content:center;align-items:center;gap:1px}
.flow-point::before{content:"";position:absolute;inset:calc(50% - var(--rail)/2) 0 auto;
 height:calc(var(--rail) + var(--hair));border-block:var(--hair) solid var(--wire-front);pointer-events:none}
.flow-unplaced{display:flex;align-items:center;justify-content:end;gap:4px;margin:0 0 4px;color:var(--muted);font-size:12px}
.flow-pin,.exec-pin{position:relative;z-index:1;display:grid;place-items:center;flex:none;
 min-width:34px;width:auto;padding-inline:5px;white-space:nowrap;box-sizing:border-box;
 background:var(--bg);height:26px;border:var(--hair) solid var(--wire-front);border-radius:50%;color:var(--fg);
 font-size:13px;line-height:1;cursor:pointer}
.flow-pin::before,.exec-pin::before{content:"";position:absolute;inset:3px;
 border:var(--hair) solid var(--wire-back);border-radius:50%;pointer-events:none}
.flow-pin::after{display:none;content:"";position:absolute;top:100%;left:50%;transform:translateX(-50%);box-sizing:content-box;
 width:var(--rail);height:13px;border-inline:var(--hair) solid var(--wire-front);pointer-events:none}
.question-tabs{flex:1;justify-content:end;gap:4px}
.question-tabs label{flex:0 1 auto;max-width:32%;line-height:1.35;border-block:var(--hair) solid transparent}
.question-tabs label:has(b){padding-inline:7px}
.question-tabs b{font-variant-numeric:tabular-nums;color:var(--accent)}
.decision-index{border-top:var(--hair) solid var(--guide);padding-block:6px}
.decision-panels{margin:6px var(--depth) var(--depth) 0}
.exec-decision{position:relative;padding:10px clamp(12px,1.4vw,20px);
 border:var(--hair) solid var(--wire-front)}
.exec-decision::before{content:"";position:absolute;inset:calc(-1 * var(--hair));
 transform:translate(var(--depth),var(--depth));border:var(--hair) solid var(--wire-back);pointer-events:none}
.decision-corners{position:absolute;inset:calc(-1 * var(--hair))
 calc(-1 * (var(--depth) + var(--hair))) calc(-1 * (var(--depth) + var(--hair))) calc(-1 * var(--hair));
 pointer-events:none}
.decision-corners svg{position:absolute;width:var(--depth);height:var(--depth);overflow:visible;
 fill:none;stroke:var(--wire-back);stroke-width:var(--hair)}
.decision-corners svg:nth-child(1){top:0;left:0}
.decision-corners svg:nth-child(2){top:0;right:0}
.decision-corners svg:nth-child(3){bottom:0;left:0}
.decision-corners svg:nth-child(4){bottom:0;right:0}
.decision-number,.decision-context,.decision-impact,.decision-links{font-size:13px;color:var(--muted)}
.decision-number{color:var(--accent);margin:0}
.exec-decision h3{font-size:clamp(20px,2.2vw,30px);line-height:1.25;letter-spacing:-.027em;margin:3px 0}
.decision-links{display:flex;gap:3px 17px;flex-wrap:wrap;align-items:baseline}
.decision-links details[open]{flex-basis:100%}
.decision-links a,.decision-links summary{min-height:28px;align-content:center}
.fig.struct .band{fill:none;stroke:var(--wire-front);stroke-width:var(--hair);
 vector-effect:non-scaling-stroke}
.fig.struct .bx{fill:none;stroke-width:var(--hair)}
.structure-tabs{border-block-end:var(--hair) solid var(--guide);margin-block-start:8px}
.structure-tabs label{border-block-end:var(--hair) solid transparent}
.structure-views>#show-backend:checked ~ .structure-tabs label[for="show-backend"],
.structure-views>#show-components:checked ~ .structure-tabs label[for="show-components"],
.structure-views>#show-relations:checked ~ .structure-tabs label[for="show-relations"]{
 color:var(--fg);font-weight:650;border-block-end-color:var(--wire-front)}
.structure-views>#show-backend:focus-visible ~ .structure-tabs label[for="show-backend"],
.structure-views>#show-components:focus-visible ~ .structure-tabs label[for="show-components"],
.structure-views>#show-relations:focus-visible ~ .structure-tabs label[for="show-relations"]{
 outline:1px solid var(--focus);outline-offset:-2px}
.structure-views>#show-backend:checked ~ #structure-backend,
.structure-views>#show-components:checked ~ #structure-components,
.structure-views>#show-relations:checked ~ #structure-relations{display:block}
.key-mini{display:flex;align-items:center;gap:6px 14px;margin:6px 0;padding:0;list-style:none;
 font-size:13px;color:var(--warn)}
.key-mini li{display:flex;align-items:center;gap:4px;white-space:nowrap}
.key-mini svg{width:24px;height:16px;flex:none}
.data-retention{color:var(--warn);font-weight:650;font-size:14px}
.key-details>summary,.data-sequence>summary,.intent-details>summary{min-height:30px;align-content:center}
.fig.bar .seg{fill:none;stroke:var(--guide);stroke-width:var(--hair);vector-effect:non-scaling-stroke}
.fig.bar .seg.risk{stroke:var(--risk)}
.fig.bar .seg.warn{stroke:var(--warn)}
.intent-row{padding-block:8px;border-block-start:var(--hair) solid var(--guide)}
.intent-marks{display:flex;flex-wrap:wrap;gap:2px 12px;margin:0 0 6px;font-size:14px}
.intent-status{font-weight:650;color:var(--muted)}
.intent-reference,[data-alignment="blank"] .intent-status,[data-alignment="unverified"] .intent-status{color:var(--warn)}
[data-alignment="conflict"] .intent-status{color:var(--risk)}
.intent-comparison{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:6px;margin:0}
.intent-comparison>div{padding:7px 10px;border:var(--hair) solid var(--wire-front)}
[data-alignment="conflict"] .intent-comparison>div:last-child{border-color:var(--risk)}
[data-alignment="blank"] .intent-comparison>div:last-child,
[data-alignment="unverified"] .intent-comparison>div:last-child{border-color:var(--warn)}
[data-alignment="unverified"] .intent-comparison>div:last-child{border-style:dashed}
.intent-comparison dt,.intent-comparison dd strong{color:var(--muted);font-size:13px;font-weight:650}
.intent-comparison dd{margin:2px 0 0}
.intent-note{margin:5px 0 0;font-size:14px}
.exec-visuals{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,170px),1fr));gap:10px;margin:7px 0 14px}
.exec-model,.exec-scene{min-width:0;padding:8px;border:var(--hair) solid var(--guide)}
.exec-panel-title{display:flex;align-items:center;gap:4px;flex-wrap:wrap;margin-bottom:4px}
.exec-panel-title h3,.exec-scene h3{font-size:14px;margin:0}
.exec-blocks{list-style:none;margin:0;padding:0 8px;border:var(--hair) solid var(--guide)}
.exec-block{font-size:13px;display:flex;gap:5px;align-items:center;min-height:25px;padding:2px 0}
.exec-block+.exec-block{border-top:var(--hair) solid var(--guide)}
.exec-slot{height:10px;flex:1 0 16%;border-bottom:var(--hair) solid var(--guide)}
.exec-block.action{font-weight:650}
.exec-channel .exec-block{min-height:37px}
.exec-channel .exec-slot{flex:0 1 35%;min-width:8px}
.exec-status{display:block;font-size:13px;color:var(--warn)}
.exec-art{position:relative;display:grid;place-items:center;min-height:112px}
.exec-art svg{height:112px;max-width:100%;color:var(--fg);stroke:currentColor;stroke-width:1;
 stroke-linecap:round;stroke-linejoin:round;fill:none}
.exec-art .exec-prop{stroke:var(--warn)}
.exec-art .exec-ground{stroke:var(--muted)}
.exec-scene-pins{position:absolute;inset:5px 5px auto auto;display:flex;gap:4px}
.exec-scene p,.exec-scene blockquote{font-size:14px;margin:3px 0}
.exec-scene blockquote{padding-inline-start:8px;border-inline-start:var(--hair) solid var(--guide)}
.brief-drawers{margin-block-start:20px;border-top:var(--hair) solid var(--guide)}
.brief-drawer{min-width:0;border-bottom:var(--hair) solid var(--guide)}
.brief-drawer>summary{font-size:14px;color:var(--muted);min-height:34px;align-content:center}
.brief-drawer[open]>summary{border-bottom:var(--hair) solid var(--guide);color:var(--fg)}
.brief-drawer>summary:hover{color:var(--fg)}
.role-index{display:flex;flex-wrap:wrap;gap:0 16px}
@media (min-width:661px){
 .brief-sheet{min-block-size:calc(100vh - 48px)}
 html[lang="en"] .question-tabs .question-title{position:absolute;clip-path:inset(50%);width:1px;height:1px;overflow:hidden}
 html[lang="en"] .flow-role{visibility:hidden}
 html[lang="en"] .decision-context{display:none}
 html[lang="en"] .question-tabs label{min-width:44px;justify-content:center}
 .flow-strip{padding-bottom:10px}
 .flow-strip::after{bottom:28px}
 .exec-flow:has(#mode-flow:checked)~.decision-index{position:relative}
 .exec-flow:has(#mode-flow:checked)~.decision-index::before{content:"";position:absolute;left:-12px;top:-9px;
 bottom:calc(-6px - var(--hair));width:var(--rail);border-inline:var(--hair) solid var(--wire-front)}
 .flow-pin::after{height:22px}
 .flow-strip::before{content:"";display:var(--branch-display,none);position:absolute;
 left:-12px;bottom:-3px;width:calc(var(--branch-end,calc((var(--branch-stage) - .5) * 100% / var(--stages))) + 12px + var(--rail)/2);
 height:var(--rail);border-block:var(--hair) solid var(--wire-front);pointer-events:none}
 .decision-index::before{display:var(--branch-display,none)}
 .decision-index::after{content:"";display:var(--branch-display,none);position:absolute;
 bottom:-7px;left:-12px;width:12px;height:var(--rail);border-block:var(--hair) solid var(--wire-front)}
}
@media (max-width:660px){
 :root{--depth:3px;--rail:2px}
 main{padding:4px 16px 24px}
 .page-nav-inner{padding-inline:12px;gap:0 3px;font-size:12px}
 .page-nav a{padding-inline:3px}
 .intent-comparison{grid-template-columns:1fr}
 .key-mini{gap:6px}
 .key-mini svg{width:18px;height:14px}
 .exec-intro{padding-block:4px 3px}
 .exec-summary{font-size:14px}
 .exec-users,.brief-jumps,.brief-warnings{font-size:12px}
 .brief-warnings{margin-bottom:3px;padding-block:5px}
 .brief-sheet{min-block-size:calc(100vh - 42px)}
 .brief-warnings .warning-text,.brief-warnings .brief-risk{display:none}
 .brief-mobile-risk{display:block}
 .brief-mobile-risk[open]{flex-basis:100%}
 .brief-warnings li{display:flex;gap:0 10px;align-items:center;flex-wrap:wrap}
 .brief-mobile-risk>summary,.brief-warnings label,.brief-warnings li>a{min-height:28px;align-content:center}
 .exec-flow{margin-block:6px 0}
 .flow-head{gap:0}
 .mode-tabs label,.question-tabs label{min-height:44px;font-size:12px}
 .mode-tabs label{padding-inline:6px}
 .flow-strip{margin-top:0;padding-bottom:9px}
 .flow-strip::after{bottom:27px}
 .flow-step strong{font-size:12px;padding-inline:2px}
 .flow-role{display:none}
 .decision-index{display:block;padding-block:4px}
 .question-tabs{display:grid;grid-template-columns:minmax(0,1fr);gap:0}
 .question-tabs label{max-width:none;min-height:44px;padding:3px 4px}
 .question-tabs label+label{border-top-color:var(--guide)}
 .question-tabs .question-title{min-width:0;white-space:normal;overflow-wrap:anywhere}
 .decision-panels{margin-top:2px}
 .exec-decision h3{font-size:18px}
 .decision-context{white-space:normal;overflow-wrap:anywhere}
 .decision-links{gap:1px 12px}
 .decision-links a,.decision-links summary,.brief-drawer>summary{min-height:44px}
 .brief-drawers{margin-block-start:14px}
}
@media print{
 .page-nav{display:none}
 .exec-decision,.view-panel{display:block!important}
 .brief-sheet{min-block-size:0}
}
"""
