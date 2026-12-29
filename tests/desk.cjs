// Lightweight contract check for Frappe form event registration and action visibility.
const assert = require("node:assert/strict");
const forms = new Map();
global.frappe = {
  ui: { form: { on: (name, events) => forms.set(name, events) } },
  utils: { escape_html: String },
  call: async ({method}) => ({message:method.endsWith("configuration") ? {mode:"managed",providers:{primary:[]}} : {stale:false,outline:["One","Two"]}})
};
require("../business_plans/public/js/studio.js");
assert.equal(forms.size,8);
require("../business_plans/public/js/funding_desk.js");
assert.equal(forms.size,9);
assert(forms.has("Funding Desk"));
require("../business_plans/public/js/validation_desk.js");
assert.equal(forms.size,10);
assert(forms.has("Validation Desk"));
async function view(doctype,fields={}) {
  const buttons=new Map();
  const frm={
    doc:{doctype,name:"test",modified:"now",...fields},
    fields_dict:{comparison:{$wrapper:{html(){}}}},
    add_custom_button:(label,fn)=>buttons.set(label,fn),
    add_child:(key,value)=>frm.doc[key].push(value),
    refresh_field(){}, is_new:()=>false, set_intro(){}, toggle_display(){}, set_df_property(){},
    disable_form(){this.disabled=true;}
  };
  await forms.get(doctype).refresh(frm);
  return {buttons,frm};
}
(async()=>{
  assert.equal((await view("Business Plan")).buttons.size,4);
  const draft=await view("Business Pitch Deck",{slides:[]});
  draft.buttons.get("Add outline")();
  assert.equal(draft.frm.doc.slides.length,2);
  assert(!draft.buttons.has("Present"));
  const deck=await view("Business Pitch Deck",{reviewed:1,slides:[{}]});
  for(const name of ["Present","PPTX","PDF","Revise slide"]) assert(deck.buttons.has(name));
  assert((await view("Business Elevator Pitch")).buttons.has("30 seconds"));
  assert((await view("Business Pitch Script")).buttons.has("Generate draft"));
  assert((await view("Business Pitch Rehearsal")).buttons.has("Begin"));
  assert((await view("Business Plans AI Settings")).frm.disabled);
  console.log("Desk event contracts passed");
})();
