import test from 'node:test';
import assert from 'node:assert/strict';
import { DEFAULT_FILTERS, searchBody, menuPath, flattenDishes, cartMutation } from '../src/discoveryApi.js';
import { normalizeDishName, imageKey } from '../src/foodImages.js';
const profile={budget:500,diet:'veg',allergens:['peanut']};
test('search sends typed filters, preserves server profile intersection and result limit',()=>{
  const body=searchBody({...DEFAULT_FILTERS,dish:' dosa ',minPrice:'100',maxPrice:'260',diet:'jain',allergens:['soy'],eta:'30',withinBudget:true,sort:'price'},profile);
  assert.equal(body.dish_name,'dosa');assert.equal(body.min_price,100);assert.equal(body.max_price,260);assert.equal(body.max_total,500);assert.equal(body.diet,'jain');assert.deepEqual(body.excluded_allergens,['soy']);assert.equal(body.max_eta_minutes,30);assert.equal(body.limit,20);assert.equal(body.sort_by,'price');
});
test('invalid range fails before sending a request',()=>assert.throws(()=>searchBody({...DEFAULT_FILTERS,minPrice:'500',maxPrice:'200'},profile),/Minimum price/));
test('menu carries extra diet and allergen constraints to backend',()=>assert.equal(menuPath('R/1',{diet:'jain',allergens:['soy','dairy']}),'/api/restaurants/R%2F1/menu?diet=jain&excluded_allergens=dairy&excluded_allergens=soy'));
test('cart uses authoritative dish id and persists selected constraints, not per-dish price cap',()=>{
  assert.deepEqual(cartMutation({id:'D0010'},2,{...DEFAULT_FILTERS,diet:'jain',allergens:['soy'],maxPrice:'300',eta:'30',withinBudget:true},profile),{operation:'set',dish_id:'D0010',quantity:2,diet:'jain',excluded_allergens:['soy'],max_total:500,max_eta_minutes:30});
  assert.equal(cartMutation({id:'D0010'},2,{...DEFAULT_FILTERS,maxPrice:'300'},profile).max_total,null);
  assert.equal(cartMutation({id:'D0010'},0,DEFAULT_FILTERS,profile).operation,'remove');
});
test('sorts only the server-returned cards, without inventing catalogue items',()=>{const matches=[{restaurant:{id:'R1'},dishes:[{id:'D1',price:120},{id:'D2',price:100}]}];assert.deepEqual(flattenDishes(matches,'price').map(x=>x.dish.id),['D2','D1']);});
test('variants share representative image keys and veg seafood fallback is not a seafood photo',()=>{assert.equal(normalizeDishName('Kadai Paneer (Regular)'),'kadai paneer');assert.equal(imageKey('Kadai Paneer (Large)','North Indian','veg'),'paneer');assert.equal(imageKey('Unknown','Seafood','veg'),'thali');});
