from collections import OrderedDict

from django.db.models import NOT_PROVIDED
from django.test import TestCase
from django.utils.timezone import now as django_now

import mock

from unicef_api_gateway_sync.exceptions import ApiGatewayException
from unicef_api_gateway_sync.synchronizers import (
    FileDataSynchronizer,
    MultiModelDataSynchronizer,
    ApiGatewayDataSynchronizer,
)
from unicef_api_gateway_sync.log.models import ApiGatewayLog
import pytest

FAUX_UNICEF_API_GATEWAY_URL = "https://api.example.com/foo.svc/"


class _MySynchronizer(ApiGatewayDataSynchronizer):
    """Bare bones synchronizer class. Exists because ApiGatewayDataSynchronizer is abstract; this is concrete but"""

    ENDPOINT = "GetSomeStuff_JSON"

    def _convert_records(self, records):
        pass

    def _save_records(self, records):
        pass


class TestApiGatewayDataSynchronizerInit(TestCase):
    """Exercise initialization of ApiGatewayDataSynchronizer class"""

    def setUp(self):
        self.synchronizer_class = _MySynchronizer

    def test_instantiation_no_business_area_code(self):
        """Ensure I can't create a synchronizer without specifying a business_area_code"""
        with pytest.raises(ApiGatewayException) as context_manager:
            self.synchronizer_class()

        assert str(context_manager.value) == "business_area_code is required"

    def test_instantiation_no_endpoint(self):
        """Ensure I can't create a synchronizer without specifying an endpoint"""

        class _MyBadSynchronizer(self.synchronizer_class):
            """Synchronizer class that doesn't set self.ENDPOINT"""

            ENDPOINT = None

        test_business_area_code = "ABC"

        with pytest.raises(ApiGatewayException) as context_manager:
            _MyBadSynchronizer(business_area_code=test_business_area_code)

        assert str(context_manager.value) == "You must set the ENDPOINT name"

    @mock.patch("unicef_api_gateway_sync.synchronizers.logger.info")
    def test_instantiation_positive(self, mock_logger_info):
        """Exercise successfully creating a synchronizer"""
        test_business_area_code = "ABC"

        self.synchronizer_class(business_area_code=test_business_area_code)

        # Ensure msgs are logged
        assert mock_logger_info.call_count == 1
        expected_msg = "Synchronizer is _MySynchronizer - None ABC"
        assert mock_logger_info.call_args_list[0][0] == (expected_msg,)
        assert mock_logger_info.call_args_list[0][1] == {}


class TestApiGatewayDataSynchronizerSync(TestCase):
    """Exercise the sync() method of ApiGatewayDataSynchronizer class"""

    def _assertApiGatewayLogFundamentals(
        self,
        total_records,
        total_processed,
        details="",
        exception_message="",
        successful=True,
    ):
        """Assert common properties of the ApiGatewayLog record that should have been created during a test. Populate
        the method parameters with what you expect to see in the ApiGatewayLog record.
        """
        sync_logs = ApiGatewayLog.objects.all()

        assert len(sync_logs) == 1

        sync_log = sync_logs[0]

        assert sync_log.handler_name == "_MySynchronizer"
        assert sync_log.total_records == total_records
        assert sync_log.total_processed == total_processed
        assert sync_log.successful == successful
        if details:
            assert sync_log.details == details
        else:
            assert sync_log.details in ("", None)
        if exception_message:
            assert sync_log.exception_message == exception_message
        else:
            assert sync_log.exception_message in ("", None)
        # date_processed is a datetime; there's no way to know the exact microsecond it should contain. As long as
        # it's within a few seconds of now, that's good enough.
        delta = django_now() - sync_log.date_processed
        assert delta.seconds < 5

    def setUp(self):
        assert ApiGatewayLog.objects.all().count() == 0
        self.test_business_area_code = "ABC"
        self.synchronizer_class = _MySynchronizer

    @mock.patch("unicef_api_gateway_sync.synchronizers.logger.info")
    def test_sync_positive(self, mock_logger_info):
        """Test calling sync() for the mainstream case of success. Tests the following --
        - A ApiGatewayLog instance is created and has the expected values
        - # of records returned by api gateway can differ from the # returned by synchronizer._convert_records()
        - synchronizer._save_records() can return an int (instead of a dict)
        - The int returned by synchronizer._save_records() is recorded properly in the ApiGatewayLog record
        - logger.info() is called as expected
        - All calls to synchronizer methods have expected args
        """
        synchronizer = self.synchronizer_class(business_area_code=self.test_business_area_code)

        # These are the dummy records that vision will "return" via mock_loader.get()
        api_records = [42, 43, 44]
        # These are the dummy records that synchronizer._convert_records() will return. It's intentionally a different
        # length than api_records to test that these two sets of records are treated differently.
        converted_records = [42, 44]

        mock_loader = mock.Mock()
        mock_loader.url = "http://example.com"
        mock_loader.get.return_value = api_records
        MockLoaderClass = mock.Mock(return_value=mock_loader)

        synchronizer.LOADER_CLASS = MockLoaderClass

        mock_convert_records = mock.Mock(return_value=converted_records)
        synchronizer._convert_records = mock_convert_records

        # synchronizer._save_records() should logically return the # of records saved but we're going to make it
        # do something different to ensure that its return value is respected.
        mock_save_records = mock.Mock(return_value=99)
        synchronizer._save_records = mock_save_records

        # Setup is done, now call sync().
        synchronizer.sync()

        assert MockLoaderClass.call_count == 1
        assert MockLoaderClass.call_args[0] == ()
        assert MockLoaderClass.call_args[1] == {
            "businessarea": self.test_business_area_code,
            "endpoint": "GetSomeStuff_JSON",
        }

        assert mock_loader.get.call_count == 1
        assert mock_loader.get.call_args[0] == ()
        assert mock_loader.get.call_args[1] == {}

        assert mock_convert_records.call_count == 1
        assert mock_convert_records.call_args[0] == (api_records,)
        assert mock_convert_records.call_args[1] == {}

        assert mock_save_records.call_count == 1
        assert mock_save_records.call_args[0] == (converted_records,)
        assert mock_save_records.call_args[1] == {}

        # The first two calls to logger.info()  are part of the instantiation of ApiGatewayDataLoader so I don't need to
        # test them here.
        assert mock_logger_info.call_count == 3
        expected_msg = "{} records returned from get".format(len(api_records))
        assert mock_logger_info.call_args_list[1][0] == (expected_msg,)
        assert mock_logger_info.call_args_list[1][1] == {}
        expected_msg = "{} records returned from conversion".format(len(converted_records))
        assert mock_logger_info.call_args_list[2][0] == (expected_msg,)
        assert mock_logger_info.call_args_list[2][1] == {}

        self._assertApiGatewayLogFundamentals(len(converted_records), 99)

    def test_sync_save_records_returns_dict(self):
        """Test calling sync() when _save_records() returns a dict. Tests that sync() provides default values
        as necessary and that values in the dict returned by _save_records() are logged.
        """
        synchronizer = self.synchronizer_class(business_area_code=self.test_business_area_code)

        # These are the dummy records that vision will "return" via mock_loader.get()
        records = [42, 43, 44]

        mock_loader = mock.Mock()
        mock_loader.get.return_value = records
        MockLoaderClass = mock.Mock(return_value=mock_loader)

        synchronizer.LOADER_CLASS = MockLoaderClass

        mock_convert_records = mock.Mock(return_value=records)
        synchronizer._convert_records = mock_convert_records

        # I'm going to call sync() twice and test a different value from _save_records() each time.
        # The first dict is empty to prove that sync() behaves properly even when expected values are missing.
        # The second dict contains all expected values, plus an unexpected key/value pair. The extra ensures
        # sync() isn't tripped up by that.
        save_return_values = [
            {},
            {
                "processed": 100,
                "details": "Hello world!",
                "total_records": 200,
                "foo": "bar",
            },
        ]
        mock_save_records = mock.Mock(side_effect=save_return_values)
        synchronizer._save_records = mock_save_records

        # Setup is done, now call sync().
        synchronizer.sync()

        self._assertApiGatewayLogFundamentals(len(records), 0)

        # Get rid of this log record to simplify the remainder of the test.
        ApiGatewayLog.objects.all()[0].delete()

        # Call sync again.
        synchronizer.sync()

        self._assertApiGatewayLogFundamentals(200, 100, details="Hello world!")

    def test_sync_passes_loader_kwargs(self):
        """Test that LOADER_EXTRA_KWARGS on the synchronizer are passed to the loader."""

        class _MyFancySynchronizer(self.synchronizer_class):
            """Synchronizer class that uses LOADER_EXTRA_KWARGS"""

            def _convert_records(self, records):
                return []

            def _save_records(self, records):
                return 0

        synchronizer = _MyFancySynchronizer(
            business_area_code=self.test_business_area_code,
            FROBNICATE=True,
            POTRZEBIE=2.2,
        )

        mock_loader = mock.Mock()
        mock_loader.get.return_value = [42, 43, 44]
        MockLoaderClass = mock.Mock(return_value=mock_loader)

        synchronizer.LOADER_CLASS = MockLoaderClass

        # Setup is done, now call sync().
        synchronizer.sync()

        assert MockLoaderClass.call_count == 1
        assert MockLoaderClass.call_args[0] == ()
        assert MockLoaderClass.call_args[1] == {
            "businessarea": self.test_business_area_code,
            "endpoint": "GetSomeStuff_JSON",
            "FROBNICATE": True,
            "POTRZEBIE": 2.2,
        }

    @mock.patch("unicef_api_gateway_sync.synchronizers.logger.info")
    def test_sync_exception_handling(self, mock_logger_info):
        """Test sync() exception handling behavior."""
        synchronizer = self.synchronizer_class(business_area_code=self.test_business_area_code)

        # Force a failure in the attempt to get vision records
        def loader_get_side_effect():
            raise ValueError("Wrong!")

        mock_loader = mock.Mock()
        mock_loader.get.side_effect = loader_get_side_effect
        MockLoaderClass = mock.Mock(return_value=mock_loader)

        synchronizer.LOADER_CLASS = MockLoaderClass

        # _convert_records() and _save_records() should not be called. I mock them so I can verify that.
        mock_convert_records = mock.Mock()
        synchronizer._convert_records = mock_convert_records
        mock_save_records = mock.Mock()
        synchronizer._save_records = mock_save_records

        # Setup is done, now call sync().
        with pytest.raises(ApiGatewayException):
            synchronizer.sync()

        assert mock_convert_records.call_count == 0
        assert mock_save_records.call_count == 0

        # The first two calls to logger.info()  are part of the instantiation of ApiGatewayDataLoader so I don't need to
        # test them here.
        assert mock_logger_info.call_count == 2
        expected_msg = "sync"
        assert mock_logger_info.call_args_list[1][0] == (expected_msg,)
        assert mock_logger_info.call_args_list[1][1] == {"exc_info": True}

        self._assertApiGatewayLogFundamentals(0, 0, exception_message="Wrong!", successful=False)


class TestFileDataSynchronizer(TestCase):
    """
    Exercise initialization of FileDataSynchronizer class
    TODO: test sync maybe
    """

    def setUp(self):
        self.synchronizer_class = FileDataSynchronizer
        self.synchronizer_class.ENDPOINT = "GetSomeStuff_JSON"

    def test_instantiation_no_business_area_code(self):
        """Ensure I can't create a synchronizer without specifying a business_area_code"""
        with pytest.raises(ApiGatewayException) as context_manager:
            self.synchronizer_class()

        assert str(context_manager.value) == "You need provide the path to the file"

    def test_instantiation_no_filename(self):
        """Ensure I can't create a synchronizer without specifying a filename"""
        test_business_area_code = "ABC"

        with pytest.raises(ApiGatewayException) as context_manager:
            self.synchronizer_class(business_area_code=test_business_area_code, filename=None)

        assert str(context_manager.value) == "You need provide the path to the file"

    @mock.patch("unicef_api_gateway_sync.synchronizers.logger.info")
    def test_instantiation_positive(self, mock_logger_info):
        """Exercise successfully creating a synchronizer"""
        test_business_area_code = "ABC"
        test_filename = "tests/test.json"

        self.synchronizer_class(business_area_code=test_business_area_code, filename=test_filename)

        # Ensure msgs are logged
        assert mock_logger_info.call_count == 1
        expected_msg = "Synchronizer is FileDataSynchronizer - ABC None"
        assert mock_logger_info.call_args_list[0][0] == (expected_msg,)
        assert mock_logger_info.call_args_list[0][1] == {}


class TestMultiModelDataSynchronizer(TestCase):
    def setUp(self):
        test_business_area_code = "ABC"
        self.synchronizer_class = MultiModelDataSynchronizer
        self.synchronizer_class.ENDPOINT = "GetSomeStuff_JSON"

        self.synchronizer = self.synchronizer_class(business_area_code=test_business_area_code)

    def test_convert_records(self):
        list_records = [1, 2, 3]
        assert list_records == ApiGatewayDataSynchronizer._convert_records(self, list_records)
        list_records_str = {"ROWSET": {"ROW": [1, 2, 3]}}
        assert list_records == ApiGatewayDataSynchronizer._convert_records(self, list_records_str)
        self.assertListEqual([], ApiGatewayDataSynchronizer._convert_records(self, "abcde"))

    def _setup_sync(self):
        """set up syncronyzer class defaults and mappings"""
        self.synchronizer_class.REQUIRED_KEYS = (
            "VENDOR_CODE",
            "VENDOR_NAME",
            "date",
        )
        self.synchronizer_class.MAPPING = {
            "partner": {
                "code": "VENDOR_CODE",
                "name": "VENDOR_NAME",
                "desc": "DESCRIPTION",
                "date": "date",
                "blocked": "blocked",
            },
        }
        self.synchronizer_class.DATE_FIELDS = ["date"]
        self.synchronizer_class.FIELD_HANDLERS = {
            "partner": {
                "blocked": bool,
            }
        }
        self.synchronizer_class.MODEL_MAPPING = OrderedDict((("partner", mock.Mock()),))

    def _setup_sync_mapping_v1(self):
        self._setup_sync()

    def _setup_sync_mapping_v2(self):
        """set up partner model as callable of type types.FunctionType"""

        def f_type():
            pass

        self._setup_sync()

        self.synchronizer_class.MAPPING = {
            "partner": {
                "partner": "partner",
                "code": "VENDOR_CODE",
                "name": "VENDOR_NAME",
                "date": "date",
            },
        }
        self.synchronizer_class.MODEL_MAPPING = OrderedDict((("partner", f_type),))

    def _setup_sync_mapping_v3(self):
        """set up test data as queryable fields of partner model class"""

        self._setup_sync()
        self.synchronizer_class.MAPPING = {
            "partner": {
                "partner": "partner",
                "code": "VENDOR_CODE",
                "name": "VENDOR_NAME",
                "date": "date",
            },
        }
        self.synchronizer_class.MODEL_MAPPING = OrderedDict(
            (
                (
                    "partner",
                    {"code": "t1", "name": "n1", "date": "/Date(1375243200000)/"},
                ),
            )
        )

    def _setup_sync_mapping_v4(self):
        """set up test data to break into the `unique_together` check of the `_process_record` call"""

        def get_m_field(field):
            return m._meta.fields[field]

        self._setup_sync()
        self.synchronizer_class.MAPPING = {
            "partner": {
                "code": "VENDOR_CODE",
                "name": "VENDOR_NAME",
                "date": "date",
            },
        }

        m = mock.Mock(spec=["_meta"])
        m._meta.fields = {}
        m._meta.get_field = get_m_field

        for value in self.synchronizer_class.MAPPING["partner"]:
            mval = mock.Mock(spec=[value], value=value)
            mval.unique = False
            m._meta.fields[value] = mval

        self.synchronizer_class.m = m
        self.synchronizer_class.MODEL_MAPPING = OrderedDict((("partner", m),))

    def _setup_test_records(self):
        """set up samples of imported JSON data"""
        return [
            {
                "partner": 1,
                "VENDOR_CODE": "t1",
                "VENDOR_NAME": "n1",
                "DESCRIPTION": "desc",
                "date": "/Date(1375243200000)/",
            },
            {
                "partner": 2,
                "VENDOR_CODE": "t2",
                "VENDOR_NAME": "",
                "date": "/Date(1375243200000)/",
                "blocked": True,
            },
            {"code": "bad_key", "name": "bad_key", "date": "/Date(1375243200000)/"},
        ]

    def _assertResultFundamentals(self, records, processed, filtered):
        """Assert some of the expected values of the result of the save_records call"""
        # Usually the nr. of the importable filtered records should be the same as the nr. of imported records
        assert len(records) == 3
        assert processed == 2
        assert len(filtered) == 2

    def test_instantiation_no_business_area_code(self):
        """Ensure I can't create a synchronizer without specifying a business_area_code"""
        with pytest.raises(ApiGatewayException) as context_manager:
            self.synchronizer_class()

        assert str(context_manager.value) == "business_area_code is required"

    def test_instantiation_object_number_no_endpoint(self):
        test_business_area_code = "ABC"
        test_object_number = 1

        class _MyBadSynchronizer(self.synchronizer_class):
            """Synchronizer class that doesn't set self.ENDPOINT"""

            ENDPOINT = None

        with pytest.raises(ApiGatewayException) as context_manager:
            _MyBadSynchronizer(
                business_area_code=test_business_area_code,
                object_number=test_object_number,
            )

        assert str(context_manager.value) == "You must set the ENDPOINT name"

    @mock.patch("unicef_api_gateway_sync.synchronizers.logger.info")
    def test_instantiation_positive_with_object_number(self, mock_logger_info):
        """Exercise successfully creating a synchronizer"""
        test_business_area_code = "ABC"
        test_object_number = 1

        self.synchronizer_class(business_area_code=test_business_area_code, object_number=test_object_number)

        # Ensure correct initialisation by checking logs
        assert mock_logger_info.call_count == 1

    def test_save_records_mapping_v1(self):
        self._setup_sync_mapping_v1()
        test_records = self._setup_test_records()

        syncronizer = self.synchronizer_class(business_area_code="ABC")
        filtered = syncronizer._filter_records(test_records)
        processed = syncronizer._save_records(test_records)
        self._assertResultFundamentals(test_records, processed, filtered)

        no_records_processed = syncronizer._save_records([])
        assert no_records_processed == 0

        """
        # `_save_records` buries exceptions.. not sure how is this doable
        test_records[0]['date'] = 'Invalid Date'
        with self.assertRaises(Exception) as context_manager:
            syncronizer._save_records(test_records)
            self.assertEqual('Exception processing record', str(context_manager.exception))
        """

    def test_save_records_mapping_v2(self):
        """test with MODEL_MAPPING as a callable function"""
        self._setup_sync_mapping_v2()
        test_records = self._setup_test_records()

        syncronizer = self.synchronizer_class(business_area_code="ABC")
        filtered = syncronizer._filter_records(test_records)
        processed = syncronizer._save_records(test_records)
        self._assertResultFundamentals(test_records, processed, filtered)

        no_records_processed = syncronizer._save_records([])
        assert no_records_processed == 0

    def test_save_records_mapping_v3(self):
        """test with MODEL_MAPPING as a hard-coded set"""
        self._setup_sync_mapping_v3()
        test_records = self._setup_test_records()

        syncronizer = self.synchronizer_class(business_area_code="ABC")
        filtered = syncronizer._filter_records(test_records)
        processed = syncronizer._save_records(test_records)
        self._assertResultFundamentals(test_records, processed, filtered)

        no_records_processed = syncronizer._save_records([])
        assert no_records_processed == 0

    def test_save_records_mapping_v4(self):
        """test with MODEL_MAPPING as a Mock with filled model `unique`, `unique_together` and field `defaults`"""
        self._setup_sync_mapping_v4()
        test_records = self._setup_test_records()

        # test with full `unique_together`
        syncronizer = self.synchronizer_class(business_area_code="ABC")
        filtered = syncronizer._filter_records(test_records)

        syncronizer.m._meta.unique_together = [syncronizer.MAPPING["partner"].keys()]
        processed = syncronizer._save_records(test_records)
        self._assertResultFundamentals(test_records, processed, filtered)

        # test partial `unique_together`
        syncronizer.m._meta.unique_together = ["code", "name"]
        processed = syncronizer._save_records(test_records)
        self._assertResultFundamentals(test_records, processed, filtered)

        # add back 'desc' to the mapping to test when it's missing and it's also NOT_PROVIDED
        self.synchronizer_class.MAPPING["partner"]["desc"] = "desc"
        syncronizer.m._meta.fields["desc"] = mock.Mock(spec=["desc"], value="desc")
        syncronizer.m._meta.fields["desc"].default = NOT_PROVIDED
        processed = syncronizer._save_records(test_records)
        self._assertResultFundamentals(test_records, processed, filtered)

        no_records_processed = syncronizer._save_records([])
        assert no_records_processed == 0
