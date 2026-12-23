// Original generated representative food imagery, not photographs of real restaurants.
const groups={
  'dosa':['mysore masala dosa','masala dosa'],
  'idli':['idli sambar','medu vada','rava upma'],
  'rice':['lemon rice','jeera rice','schezwan fried rice','egg fried rice','millet khichdi'],
  'veg-biryani':['paneer biryani','egg biryani','veg dum biryani','mutton biryani'],
  'chicken-biryani':['hyderabadi chicken biryani','chicken biryani'],
  'paneer':['paneer butter masala','kadai paneer'],
  'meat-curry':['chettinad chicken','butter chicken','rogan josh','kung pao chicken','grilled chicken bowl','chicken kathi roll'],
  'chinese':['veg manchurian','chilli paneer'],
  'noodles':['veg hakka noodles'],
  'street-food':['pav bhaji','vada pav','dabeli'],
  'chaat':['pani puri','bhel puri','sprouts chaat'],
  'salad':['paneer tikka salad','quinoa salad'],
  'thali':['veg thali','veg thali coastal','chole bhature','dal makhani','aloo paratha'],
  'indian-sweets':['rasmalai','gulab jamun','fruit custard','peanut chikki'],
  'brownie':['chocolate brownie'],
  'seafood':['fish fry','crab masala','prawn curry']
};
const map=Object.fromEntries(Object.entries(groups).flatMap(([image,names])=>names.map(name=>[name,image])));
const cuisines={'north indian':'thali','south indian':'dosa','biryani':'veg-biryani','chinese':'noodles','street food':'street-food','healthy':'salad','desserts':'indian-sweets','seafood':'seafood'};
export function normalizeDishName(name){return String(name||'').toLowerCase().replace(/\s*\((?:regular|large|small|special|combo|mini|family|medium)\)\s*$/i,'').replace(/[()]/g,' ').replace(/\s+/g,' ').trim();}
export function imageKey(name,cuisine,vegType){const key=normalizeDishName(name);if(map[key])return map[key];const fallback=cuisines[String(cuisine||'').toLowerCase()]||'thali';return vegType==='veg'&&fallback==='seafood'?'thali':fallback;}
export const imageUrl=key=>`/food-images/${key}.webp`;
