import { api } from './api.js';

export const CUISINES=['North Indian','South Indian','Biryani','Chinese','Street Food','Healthy','Seafood','Desserts'];
export const ALLERGENS=['peanut','tree_nut','dairy','gluten','soy','egg','shellfish'];
export const DEFAULT_FILTERS={dish:'',restaurant:'',cuisine:'',diet:'',allergens:[],minPrice:'',maxPrice:'',rating:'',eta:'',minSpice:'',maxSpice:'',withinBudget:false,sort:'recommended'};
const optionalNumber=value=>value===''||value==null?null:Number(value);

// No client-side food safety decisions. Filters are validated and intersected
// with the authenticated profile by the commerce service.
export function searchBody(filters,profile){
  const result={restaurant_name:filters.restaurant.trim()||null,dish_name:filters.dish.trim()||null,cuisine:filters.cuisine||null,diet:filters.diet||null,excluded_allergens:[...filters.allergens].sort(),min_price:optionalNumber(filters.minPrice),max_price:optionalNumber(filters.maxPrice),max_total:filters.withinBudget?profile.budget:null,quantity:1,min_spice:optionalNumber(filters.minSpice),max_spice:optionalNumber(filters.maxSpice),min_rating:optionalNumber(filters.rating),max_eta_minutes:optionalNumber(filters.eta),sort_by:filters.sort,limit:20};
  if(result.min_price!=null&&(!Number.isInteger(result.min_price)||result.min_price<0))throw new Error('Enter a valid minimum price.');
  if(result.max_price!=null&&(!Number.isInteger(result.max_price)||result.max_price<=0))throw new Error('Enter a valid maximum price.');
  if(result.min_price!=null&&result.max_price!=null&&result.min_price>result.max_price)throw new Error('Minimum price cannot exceed maximum price.');
  if(result.min_spice!=null&&result.max_spice!=null&&result.min_spice>result.max_spice)throw new Error('Minimum spice cannot exceed maximum spice.');
  if(result.max_eta_minutes!=null&&(!Number.isInteger(result.max_eta_minutes)||result.max_eta_minutes<=0))throw new Error('Enter a delivery time greater than zero.');
  return result;
}
export const searchCatalogue=(token,body,signal)=>api('/api/restaurants/search',token,body,signal);
export function menuPath(restaurantId,filters){
  const query=new URLSearchParams();if(filters.diet)query.set('diet',filters.diet);for(const allergen of [...filters.allergens].sort())query.append('excluded_allergens',allergen);
  return `/api/restaurants/${encodeURIComponent(restaurantId)}/menu${query.size?`?${query}`:''}`;
}
export const fetchMenu=(token,path,signal)=>api(path,token,undefined,signal);

export function flattenDishes(matches,sort){
  const items=matches.flatMap(m=>m.dishes.map(dish=>({dish,restaurant:m.restaurant})));
  const cmp=sort==='price'?(a,b)=>a.dish.price-b.dish.price:sort==='rating'?(a,b)=>b.dish.rating-a.dish.rating:sort==='eta'?(a,b)=>a.dish.eta_minutes-b.dish.eta_minutes:null;
  return cmp?items.sort((a,b)=>cmp(a,b)||a.dish.id.localeCompare(b.dish.id)):items;
}
export function cartMutation(dish,quantity,filters,profile,fromMenu=false){
  if(quantity===0)return {operation:'remove',dish_id:dish.id,quantity:0};
  // Explicit diet and allergen exclusions are persisted by the server. A price
  // range filters a single dish; only Within my budget sets a cart-level cap.
  return {operation:'set',dish_id:dish.id,quantity,diet:filters.diet||null,excluded_allergens:[...filters.allergens],max_total:!fromMenu&&filters.withinBudget?profile.budget:null,max_eta_minutes:!fromMenu&&filters.eta?Number(filters.eta):null};
}
