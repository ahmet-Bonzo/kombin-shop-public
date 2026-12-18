from unittest.mock import Mock, patch
from .fixtures import ShopFixture
from shop.models import Product, ProductView
from shop.exceptions import RecommendationUnavailable
from shop.services import recommendations as rec
from shop.services.recommendations import recommend_outfit


class RecommendationTests(ShopFixture):
    def test_only_own_history_and_safe_candidates(self):
        ProductView.objects.create(user=self.user, product=self.product)
        other = self.another_product()
        ProductView.objects.create(user=self.other, product=other)
        self.another_product(name='Pasif', active=False)
        c = Mock()
        c.suggest.return_value = {'product_ids': [other.id, self.product.id],
                                  'gerekce': 'Mavi jean siyah tisortle uyumlu'}
        sonuc = recommend_outfit(self.user, c)
        self.assertEqual(sonuc['products'], [other, self.product])
        self.assertEqual(sonuc['gerekce'], 'Mavi jean siyah tisortle uyumlu')
        self.assertEqual(sonuc['kaynak'], 'llm')
        args = c.suggest.call_args.kwargs
        self.assertEqual(args['history'], [self.product.id])
        self.assertEqual({p['id'] for p in args['candidates']}, {self.product.id, other.id})
        self.assertEqual(set(args), {'history', 'candidates', 'limit'})
        self.assertEqual(set(args['candidates'][0]),
                         {'id', 'name', 'category', 'color', 'gender'})

    def test_candidate_payload_carries_no_personal_data(self):
        c = Mock()
        c.suggest.return_value = {'product_ids': []}
        recommend_outfit(self.user, c)
        gonderilen = repr(c.suggest.call_args.kwargs)
        self.assertNotIn(self.user.username, gonderilen)
        self.assertNotIn('password', gonderilen)

    def test_candidate_carries_color_and_gender(self):
        self.product.audience = Product.Audience.MEN
        self.product.save()
        c = Mock()
        c.suggest.return_value = {'product_ids': []}
        recommend_outfit(self.user, c)
        aday = next(a for a in c.suggest.call_args.kwargs['candidates']
                    if a['id'] == self.product.id)
        self.assertEqual(aday['color'], 'Siyah')
        self.assertEqual(aday['gender'], 'Erkek')

    def test_gender_defaults_to_unisex(self):
        c = Mock()
        c.suggest.return_value = {'product_ids': []}
        recommend_outfit(self.user, c)
        aday = next(a for a in c.suggest.call_args.kwargs['candidates']
                    if a['id'] == self.product.id)
        self.assertEqual(aday['gender'], 'Unisex')

    def test_filters_hallucinations_duplicates_unavailable_and_same_category(self):
        other = self.another_product()
        same = self.another_product(name='Gomlek', category=self.category)
        dead = self.another_product(name='Bitti', stock=0)
        c = Mock()
        c.suggest.return_value = {'product_ids': [99999, self.product.id, self.product.id,
                                                  same.id, dead.id, other.id]}
        sonuc = recommend_outfit(self.user, c, limit=2)
        self.assertEqual(sonuc['products'], [self.product, other])

    def test_fallback_on_unavailable(self):
        other = self.another_product()
        c = Mock()
        c.suggest.side_effect = RecommendationUnavailable('offline')
        sonuc = recommend_outfit(self.user, c)
        self.assertEqual(sonuc['products'], [self.product, other])
        self.assertEqual(sonuc['kaynak'], 'fallback')
        self.assertEqual(sonuc['gerekce'], '')

    def test_malformed_response_falls_back(self):
        for response in [None, [], {}, {'product_ids': 'bad'}, {'product_ids': [True, '1']}]:
            with self.subTest(response=response):
                c = Mock()
                c.suggest.return_value = response
                sonuc = recommend_outfit(self.user, c)
                self.assertEqual(sonuc['products'], [self.product])
                self.assertEqual(sonuc['kaynak'], 'fallback')
                self.assertEqual(sonuc['gerekce'], '')

    def test_gerekce_is_sanitized(self):
        for ham, beklenen in [(None, ''), (123, ''), ({'a': 1}, ''), ('  bosluklu  ', 'bosluklu')]:
            with self.subTest(ham=ham):
                c = Mock()
                c.suggest.return_value = {'product_ids': [self.product.id], 'gerekce': ham}
                sonuc = recommend_outfit(self.user, c)
                self.assertEqual(sonuc['gerekce'], beklenen)
                self.assertEqual(sonuc['kaynak'], 'llm')

    def test_gerekce_is_length_capped(self):
        c = Mock()
        c.suggest.return_value = {'product_ids': [self.product.id], 'gerekce': 'x' * 500}
        self.assertEqual(len(recommend_outfit(self.user, c)['gerekce']), 200)

    def test_no_candidates_no_call(self):
        self.variant.stock = 0
        self.variant.save()
        c = Mock()
        sonuc = recommend_outfit(self.user, c)
        self.assertEqual(sonuc['products'], [])
        self.assertEqual(sonuc['gerekce'], '')
        self.assertEqual(sonuc['kaynak'], 'fallback')
        c.suggest.assert_not_called()

    def test_limit_validation(self):
        for limit in [0, 6, True, 1.5]:
            with self.subTest(limit=limit), self.assertRaises(ValueError):
                recommend_outfit(self.user, Mock(), limit)

    def test_anonymous_cannot_request(self):
        from django.contrib.auth.models import AnonymousUser
        from django.core.exceptions import PermissionDenied
        c = Mock()
        with self.assertRaises(PermissionDenied):
            recommend_outfit(AnonymousUser(), c)
        c.suggest.assert_not_called()

    def test_history_limited_to_recent_20(self):
        p = self.another_product()
        ProductView.objects.create(user=self.user, product=p)
        for _ in range(20):
            ProductView.objects.create(user=self.user, product=self.product)
        c = Mock()
        c.suggest.return_value = {'product_ids': []}
        sonuc = recommend_outfit(self.user, c)
        self.assertEqual(sonuc['products'], [])
        self.assertEqual(sonuc['kaynak'], 'llm')
        self.assertEqual(c.suggest.call_args.kwargs['history'], [self.product.id] * 20)

    # --- eksik parcanin tamamlanmasi ---

    def test_outfit_is_completed_when_model_returns_too_few(self):
        jean = self.another_product()
        shoe = self.another_product(name='Ayakkabi')
        c = Mock()
        c.suggest.return_value = {'product_ids': [jean.id]}
        sonuc = recommend_outfit(self.user, c)
        self.assertEqual(sonuc['products'], [jean, self.product, shoe])
        self.assertEqual(sonuc['kaynak'], 'llm_partial')

    def test_same_category_duplicate_is_replaced_not_dropped(self):
        same = self.another_product(name='Gomlek', category=self.category)
        shoe = self.another_product(name='Ayakkabi')
        c = Mock()
        c.suggest.return_value = {'product_ids': [self.product.id, same.id]}
        sonuc = recommend_outfit(self.user, c)
        self.assertEqual(len(sonuc['products']), 2)
        self.assertEqual(sonuc['products'], [self.product, shoe])
        self.assertEqual(sonuc['kaynak'], 'llm_partial')

    def test_kaynak_stays_llm_when_model_fills_every_slot(self):
        jean = self.another_product()
        c = Mock()
        c.suggest.return_value = {'product_ids': [self.product.id, jean.id]}
        sonuc = recommend_outfit(self.user, c, limit=2)
        self.assertEqual(sonuc['products'], [self.product, jean])
        self.assertEqual(sonuc['kaynak'], 'llm')

    def test_valid_empty_list_stays_empty(self):
        self.another_product()
        c = Mock()
        c.suggest.return_value = {'product_ids': []}
        sonuc = recommend_outfit(self.user, c)
        self.assertEqual(sonuc['products'], [])
        self.assertEqual(sonuc['kaynak'], 'llm')

    # --- gerekcenin secilen urunlere karsi dogrulanmasi ---

    def test_gerekce_dropped_when_it_names_a_colour_not_in_the_outfit(self):
        c = Mock()
        c.suggest.return_value = {'product_ids': [self.product.id],
                                  'gerekce': 'Siyah tişört gümüş ayakkabıyla uyumlu.'}
        sonuc = recommend_outfit(self.user, c, limit=1)
        self.assertEqual(sonuc['products'], [self.product])
        self.assertEqual(sonuc['gerekce'], '')

    def test_gerekce_kept_when_every_colour_matches(self):
        c = Mock()
        c.suggest.return_value = {'product_ids': [self.product.id],
                                  'gerekce': 'Siyah tişört sade bir seçim.'}
        sonuc = recommend_outfit(self.user, c, limit=1)
        self.assertEqual(sonuc['gerekce'], 'Siyah tişört sade bir seçim.')

    def test_gerekce_without_any_colour_word_is_kept(self):
        c = Mock()
        c.suggest.return_value = {'product_ids': [self.product.id],
                                  'gerekce': 'Günlük kullanım için rahat bir kombin.'}
        sonuc = recommend_outfit(self.user, c, limit=1)
        self.assertEqual(sonuc['gerekce'], 'Günlük kullanım için rahat bir kombin.')

    def test_colour_word_inside_another_word_does_not_trigger(self):
        c = Mock()
        c.suggest.return_value = {'product_ids': [self.product.id],
                                  'gerekce': 'Normal kesimli, siyah bir tişört.'}
        sonuc = recommend_outfit(self.user, c, limit=1)
        self.assertEqual(sonuc['gerekce'], 'Normal kesimli, siyah bir tişört.')

    def test_gerekce_dropped_when_outfit_was_completed(self):
        jean = self.another_product()
        self.another_product(name='Ayakkabi')
        c = Mock()
        c.suggest.return_value = {'product_ids': [jean.id],
                                  'gerekce': 'Mavi jean tek başına da iyi duruyor.'}
        sonuc = recommend_outfit(self.user, c)
        self.assertEqual(sonuc['kaynak'], 'llm_partial')
        self.assertEqual(sonuc['gerekce'], '')

    def test_candidates_are_balanced_across_categories(self):
        for i in range(5):
            self.another_product(name=f'Ust{i}', category=self.category)
        self.another_product(name='Ayakkabi')
        c = Mock()
        c.suggest.return_value = {'product_ids': []}
        with patch.object(rec, 'ADAY_SINIRI', 4):
            recommend_outfit(self.user, c)
        kategoriler = {a['category'] for a in c.suggest.call_args.kwargs['candidates']}
        self.assertIn('Ayakkabi', kategoriler)
        self.assertIn('Üst', kategoriler)
