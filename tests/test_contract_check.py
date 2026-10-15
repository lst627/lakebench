import unittest

from lakebench.contract_check import valid_action_bounds
from lakebench.core import Action


class ContractCheckTests(unittest.TestCase):
    def test_image_dimensions_do_not_need_page_offsets(self):
        action = Action.model_validate({'kind':'click','x':400,'y':240,'end_x':None,'end_y':None,
                                       'key':None,'milliseconds':100,'note':'test','memory':''})
        self.assertTrue(valid_action_bounds(action, {'width':800,'height':480}))
        self.assertFalse(valid_action_bounds(action, {'width':100,'height':100}))
        self.assertFalse(valid_action_bounds(None, {'width':800,'height':480}))


if __name__ == '__main__':
    unittest.main()
