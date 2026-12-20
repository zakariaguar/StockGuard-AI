import test from "node:test"
import assert from "node:assert/strict"
import { reasonText, date, filterItems, number } from "../src/lib/domain.ts"

const rows = [
  {sku:"X-1", name:"Red mug", risk:"Normal", demand:"9"},
  {sku:"Y-2", name:"Blue mug", risk:"Critique", demand:"120"},
  {sku:"A-3", name:"Box", risk:"Indisponible", demand:null},
]
test("Search and risk filter are cumulative and case insensitive",()=>{
  assert.deepEqual(filterItems(rows,"  MUG ","Critique","sku",1),[rows[1]])
  assert.deepEqual(filterItems(rows,"X-1","","sku",1),[rows[0]])
  assert.deepEqual(filterItems(rows,"box","Normal","sku",1),[])
})
test("Numeric ordering preserves missing values at the end and source order",()=>{
  assert.deepEqual(filterItems(rows,"","","demand",-1).map(x=>x.sku),["Y-2","X-1","A-3"])
  assert.equal(filterItems(rows,"","","demand",1)[0].sku,"X-1")
  assert.equal(filterItems(rows,"","","risk",1)[0].risk,"Critique")
  assert.equal(rows[0].sku,"X-1")
})
test("Missing fields are never reported as observed zeros",()=>{
  for(const value of [null,undefined,"",NaN]) assert.equal(number(value,false,2,"UM"),"—")
  assert.equal(number(0,false,2,"UM"),"0,00 UM")
  assert.equal(date(undefined,true),"—")
})
test("Localised decimal, delta and reference date preserve magnitude and sign",()=>{
  assert.equal(number("1234.51",true,2,"MU"),"1,234.51 MU")
  assert.equal(number(-0.61,false,2,"pt",true),"-0,61 pt")
  assert.equal(number(12,true,0,"",true),"+12")
  assert.match(date("2011-12-09",false,true),/9 déc.*2011/)
  assert.match(date("2011-12-09",true,true),/9 Dec.*2011/)
})

test("English order detail preserves safety, quantities, lead-time and constraints",()=>{
  const note="Besoin de 12 u. pour préserver 23 u. de sécurité sur 7 j. Minimum financier fournisseur à vérifier sur le panier."
  assert.equal(reasonText(note,false),note)
  assert.match(reasonText(note,true),/12 units.*23 units.*7 days.*minimum supplier spend/)
  assert.match(reasonText("Aucun jour prévu après le délai fournisseur.",true),/lead time/)
})
