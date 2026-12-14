// Run the same code as the offline file with a tiny DOM stub. No browser dependencies.
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const assert = require('node:assert/strict');
const page = fs.readFileSync(path.join(__dirname,'../preview/index.html'),'utf8');
const records = page.match(/id="extract">(.+?)<\/script>/s)[1];
const js = page.match(/<script>(.+?)<\/script>/s)[1];
const nav = ['outreach','cohorts','sales'].map(view=>({
  dataset:{view}, setAttribute:(k,v)=>{}
}));
const ids = {
  extract:{textContent:records}, market:{value:'All markets'}, capwrap:{}, body:{}, download:{},
  cap:{value:'250',options:['100','250','500'].map(value=>({value}))}
};
const document = {getElementById:id=>ids[id],querySelectorAll:()=>nav};
const context = vm.createContext({document});
vm.runInContext(js,context);
let checks=0;
for (const market of ['UK','International','All markets']) {
  ids.market.value=market;
  for(const button of nav){
    button.onclick();
    for(const limit of ['100','250','500']){
      ids.cap.value=limit;
      ids.cap.onchange();
      assert.doesNotMatch(ids.body.innerHTML,/NaN|undefined|Infinity/);
      const csv=vm.runInContext('serialize()',context).trim().split('\r\n').map(r=>r.split(','));
      assert.ok(csv.every(r=>r.length===csv[0].length));
      const keys=button.dataset.view;
      assert.equal(csv.length,keys==='outreach'?5:25);
      if(keys==='outreach'){
        const k=market==='International'&&limit==='500'?250:+limit;
        assert.ok(csv.slice(1).every(r=>+r[1]===k && +r[2]<=k));
        if(market==='All markets'&&limit==='250'){
          assert.equal(+csv[1][2],165);
          assert.equal(+csv[2][4],91134.5);
        }
      }
      if(keys==='cohorts')assert.ok(csv.at(-1).slice(2).every(c=>c===''));
      if(keys==='sales'&&market==='All markets'){
        const net=csv.slice(1).reduce((a,r)=>a+Math.round(100*r[4]),0);
        assert.equal(net,1607279761);
      }
      checks++;
    }
  }
}
console.log(checks+' report and export combinations passed.');

