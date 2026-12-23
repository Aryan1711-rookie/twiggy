import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock

from pydantic import ValidationError
from app.schemas.restaurant import BrowseSearchRequest, RestaurantSearchRequest
from app.services.restaurant import search_restaurants, get_menu


def user():
    return SimpleNamespace(city='Bengaluru',diet='veg',allergens=['peanut'],budget=500,lat=12.97,lng=77.59)


def restaurant():
    return SimpleNamespace(id='R1',name='Test restaurant',city='Bengaluru',cuisine='North Indian',rating=4.5,is_open=True,lat=12.97,lng=77.59)


def dish(i,price,rating=4.0,veg_type='veg',allergens=None,jain=True):
    return SimpleNamespace(id=f'D{i}',restaurant_id='R1',name=f'Dish {i}',price=price,rating=rating,veg_type=veg_type,allergens=allergens or [],jain_friendly=jain,spice_level=2,prep_minutes=12)


class DiscoveryTests(unittest.IsolatedAsyncioTestCase):
    def test_rest_fields_do_not_change_mcp_contract(self):
        self.assertNotIn('min_price', RestaurantSearchRequest.model_fields)
        self.assertNotIn('sort_by', RestaurantSearchRequest.model_fields)
        self.assertEqual(BrowseSearchRequest().sort_by,'recommended')
        with self.assertRaises(ValidationError):
            BrowseSearchRequest(min_price=400,max_price=200)

    async def test_server_sort_before_cap_and_profile_safety(self):
        r=restaurant(); rows=[(r,dish(i,100+i*10,5-i*.1)) for i in range(7,0,-1)]
        rows.extend([(r,dish(9,10,allergens=['peanut'])),(r,dish(10,15,veg_type='nonveg'))])
        db=SimpleNamespace(execute=AsyncMock(return_value=SimpleNamespace(all=lambda:rows)))
        response=await search_restaurants(db,user(),BrowseSearchRequest(min_price=100,sort_by='price',limit=20))
        self.assertEqual(response.matched_dishes,7)
        self.assertEqual([item.price for item in response.results[0].dishes],[110,120,130,140,150])
        query=db.execute.await_args.args[0]
        self.assertIn('price >=',str(query))

    async def test_menu_intersects_extra_diet_and_allergens(self):
        r=restaurant();dishes=[dish(1,200,jain=False),dish(2,220,allergens=['soy']),dish(3,210,allergens=['peanut']),dish(4,180)]
        db=SimpleNamespace(get=AsyncMock(return_value=r),scalars=AsyncMock(return_value=SimpleNamespace(all=lambda:dishes)))
        result=await get_menu(db,user(),r.id,requested_diet='jain',excluded_allergens=['soy'])
        self.assertEqual([d.id for d in result.dishes],['D4'])
        self.assertTrue(result.orderable)

    async def test_closed_menu_never_orderable(self):
        r=restaurant();r.is_open=False
        db=SimpleNamespace(get=AsyncMock(return_value=r),scalars=AsyncMock())
        result=await get_menu(db,user(),r.id)
        self.assertFalse(result.orderable);self.assertEqual(result.dishes,[])
        db.scalars.assert_not_awaited()

if __name__=='__main__':unittest.main()
