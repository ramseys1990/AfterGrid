"use strict";
const test=require("node:test");
const assert=require("node:assert/strict");
const fs=require("node:fs");
const path=require("node:path");
const A=require("../core/appearance.js");
const T=require("../prototypes/ui/themes.js");
const core=path.join(__dirname,"../core");
const css=fs.readFileSync(path.join(core,"theme.css"),"utf8");

test("approved runtime palettes exactly match all eight prototype palettes",()=>{
  assert.deepEqual(A.choices,T.builtins.map(({id,name})=>({id,name})));
  for(const t of T.builtins){
    assert.ok(T.validate(t),t.id);
    for(const mode of ["light","dark"]){
      const selector=':root[data-ag-theme="'+t.id+'"][data-ag-mode="'+mode+'"]';
      const body=css.split(selector+"{")[1]?.split("}")[0];
      assert.ok(body,selector);
      const declarations=Object.fromEntries(body.split(";").map(x=>x.split(":")));
      for(const [k,v] of Object.entries(t[mode]))assert.equal(declarations["--ag-"+k],v);
      assert.equal(declarations["--ag-radius"],t.radius+"px");
      assert.equal(declarations["color-scheme"],mode);
    }
  }
});
test("unknown and malformed preferences never become CSS or settings",()=>{
  for(const value of [null,[],{},42,{theme:"local.unreviewed",mode:"bad",density:"bad",motion:"true"},{theme:"../../x",mode:"url(https://example.com)"}]){
    assert.deepEqual(A.normalize(value),A.defaults);
  }
  assert.deepEqual(A.decode("{"),A.defaults);
  assert.deepEqual(A.decode("null"),A.defaults);
  const clean={theme:"essential",mode:"system",density:"compact",motion:true};
  assert.deepEqual(A.decode(JSON.stringify({...clean,extra:"ignored"})),clean);
  const el={dataset:{}};
  A.apply(el,clean,false);
  assert.deepEqual(el.dataset,{agTheme:"essential",agMode:"light",agDensity:"compact",agMotion:"reduced"});
  A.apply(el,clean,true);
  assert.equal(el.dataset.agMode,"dark");
});
test("every served core page loads only bundled appearance assets",()=>{
  for(const file of ["index.html","maps.html","communications.html","native-setup.html"]){
    const html=fs.readFileSync(path.join(core,file),"utf8");
    assert.match(html,/href="\/theme\.css"/);
    assert.match(html,/src="\/appearance\.js"/);
  }
  const script=fs.readFileSync(path.join(core,"appearance.js"),"utf8");
  assert.deepEqual([...script.matchAll(/\bfetch\("([^"]+)"/g)].map(m=>m[1]),["/api/themes"]);
  assert.doesNotMatch(script,/\b(XMLHttpRequest|WebSocket|EventSource)\s*\(/);
  assert.doesNotMatch(script,/\.innerHTML\s*=/);
  assert.doesNotMatch(css,/url\s*\(/i);
  const docker=fs.readFileSync(path.join(core,"Dockerfile"),"utf8");
  assert.match(docker,/COPY .*theme\.css appearance\.js /);
  const app=fs.readFileSync(path.join(core,"app.py"),"utf8");
  assert.match(app,/@api.get\("\/theme\.css"\)/);
  assert.match(app,/@api.get\("\/appearance\.js"\)/);
});

test("custom preferences remain constrained to installed choices",()=>{
  const available=A.choices.concat([{id:"local.expedition",name:"Expedition"}]);
  assert.equal(A.decode(null,available,"local.expedition").theme,"local.expedition");
  assert.equal(A.normalize({theme:"local.expedition"},available).theme,"local.expedition");
  assert.equal(A.normalize({theme:"local.expedition"}).theme,"overwatch");
  const el={dataset:{}};A.apply(el,{theme:"local.expedition",mode:"system"},false,available);
  assert.equal(el.dataset.agTheme,"local.expedition");
  assert.equal(el.dataset.agMode,"light");
});
test("bundled editable templates match approved palettes",()=>{
  const templates=JSON.parse(fs.readFileSync(path.join(core,"theme-templates.json"),"utf8"));
  for(const t of T.builtins){
    const p=templates[t.id];
    assert.ok(T.validatePackage(p));
    assert.deepEqual(p.theme.light,t.light);
    assert.deepEqual(p.theme.dark,t.dark);
  }
});
