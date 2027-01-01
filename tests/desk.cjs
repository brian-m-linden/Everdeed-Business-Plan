// Lightweight contract check for Frappe form event registration and action visibility.
const assert = require("node:assert/strict");
const forms = new Map();
global.frappe = {
  ui: { form: { on: (name, events) => forms.set(name, events) } },
  utils: { escape_html: String },
  confirm: (_message, fn) => fn(),
  call: async ({method}) => ({message:method.endsWith("configuration") ? {mode:"managed",providers:{primary:[]}} : {stale:false,outline:["One","Two"]}})
};
global.$ = (element) => ({attr:(key)=>element.dataset?.[key.replace(/^data-/,"")]});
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
  const canvasHandlers=new Map();
  const canvas={content:"",html(value){this.content=value;},find(selector){return {on:(event,fn)=>canvasHandlers.set(selector+event,fn),text(value){this.textValue=value;}}}};
  const slideTable={hide(){this.hidden=true;}};
  const frm={
    doc:{doctype,name:"test",modified:"now",...fields},
    fields_dict:{comparison:{$wrapper:{html(){}}},studio_canvas:{$wrapper:canvas},slides:{$wrapper:slideTable}},
    add_custom_button:(label,fn)=>buttons.set(label,fn),
    add_child:(key,value)=>frm.doc[key].push(value),
    refresh_field(){}, dirty(){this.doc.__unsaved=1;}, is_new:()=>false, set_intro(){}, toggle_display(){}, set_df_property(){},
    disable_form(){this.disabled=true;}
  };
  await forms.get(doctype).refresh(frm);
  return {buttons,frm,canvas,canvasHandlers,slideTable};
}
(async()=>{
  assert.equal((await view("Business Plan")).buttons.size,4);
  const draft=await view("Business Pitch Deck",{slides:[]});
  draft.buttons.get("Add outline")();
  assert.equal(draft.frm.doc.slides.length,2);
  assert(!draft.buttons.has("Present"));
  const deck=await view("Business Pitch Deck",{reviewed:1,slides:[{}]});
  for(const name of ["Present","PPTX","PDF","Revise slide"]) assert(deck.buttons.has(name));
  assert(deck.slideTable.hidden);
  assert(deck.canvas.content.includes("ev-slide-stage"));
  assert(deck.canvas.content.includes("data-edit=\"notes\""));
  const visualDraft=await view("Business Pitch Deck",{slides:[]});
  assert(visualDraft.canvas.content.includes("Your first slide is a starting point"));
  visualDraft.canvasHandlers.get("[data-add]click")();
  assert.equal(visualDraft.frm.doc.slides.length,1);
  assert(visualDraft.canvas.content.includes("Slide title"));
  visualDraft.canvasHandlers.get('[data-edit]input').call({dataset:{edit:"title"},value:"A clear problem"});
  assert.equal(visualDraft.frm.doc.slides[0].title,"A clear problem");
  visualDraft.canvasHandlers.get("[data-add]click")();
  assert.equal(visualDraft.frm.doc.slides.length,2);
  visualDraft.canvasHandlers.get("[data-move]click").call({dataset:{move:"-1"}});
  assert.equal(visualDraft.frm.doc.slides[0].title,"New slide");
  assert.equal(visualDraft.frm.doc.slides[0].idx,1);
  visualDraft.canvasHandlers.get("[data-duplicate]click")();
  assert.equal(visualDraft.frm.doc.slides.length,3);
  visualDraft.canvasHandlers.get("[data-delete]click")();
  assert.equal(visualDraft.frm.doc.slides.length,2);
  assert((await view("Business Elevator Pitch")).buttons.has("30 seconds"));
  assert((await view("Business Pitch Script")).buttons.has("Generate draft"));
  assert((await view("Business Pitch Rehearsal")).buttons.has("Begin"));
  assert((await view("Business Plans AI Settings")).frm.disabled);
  console.log("Desk event contracts passed");
})();
