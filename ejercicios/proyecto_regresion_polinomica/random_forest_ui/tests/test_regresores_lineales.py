import io
import unittest
from pathlib import Path
import joblib
import numpy as np
from streamlit.testing.v1 import AppTest
from modelo import datos_ejemplo, entrenar, crear_estimador


class RegresoresLinealesTests(unittest.TestCase):
    def test_pipeline_and_export(self):
        df = datos_ejemplo().head(100)
        features = list(df.columns[:-1])
        for algoritmo in ['lasso', 'ridge', 'elastic_net']:
            with self.subTest(algoritmo=algoritmo):
                pipe, result, metrics, _ = entrenar(df, 'objetivo', features, {}, algoritmo=algoritmo)
                self.assertEqual(len(metrics), 5)
                self.assertTrue(np.isfinite(list(metrics.values())).all())
                self.assertFalse(set(pipe.training_indices_) & set(result.index))
                fit = pipe.training_indices_
                np.testing.assert_allclose(pipe.named_steps['standardscaler'].mean_, df.loc[fit, features].mean())
                buf = io.BytesIO()
                joblib.dump(pipe, buf)
                buf.seek(0)
                np.testing.assert_allclose(joblib.load(buf).predict(df.loc[result.index, features]), result.predicho)

    def test_pages_and_controls(self):
        for filename, algoritmo in [('Lasso', 'lasso'), ('Ridge', 'ridge'), ('Elastic_Net', 'elastic_net')]:
            with self.subTest(algoritmo=algoritmo):
                app = AppTest.from_file(str(Path.cwd() / 'pages' / f'{filename}.py'), default_timeout=45).run()
                self.assertFalse(app.exception, str(app.exception))
                self.assertFalse(app.error, str(app.error))
                params = app.session_state[algoritmo+':entrenamiento_principal']['modelo'].steps[-1][1].get_params()
                self.assertEqual(set(params), set(crear_estimador(algoritmo).get_params()))
                alpha = next(x for x in app.number_input if x.label == 'model__alpha')
                alpha.set_value(0.1).run()
                self.assertFalse(app.exception, str(app.exception))
                self.assertFalse(app.error, str(app.error))
                if algoritmo == 'ridge':
                    next(x for x in app.checkbox if x.label == 'model__positive').check().run()
                    self.assertFalse(app.exception, str(app.exception))
                    self.assertFalse(app.error, str(app.error))
                    solver = next(x for x in app.selectbox if x.label == 'model__solver')
                    self.assertEqual(solver.options, ['auto', 'lbfgs'])
                    solver.select('lbfgs').run()
                else:
                    next(x for x in app.selectbox if x.label == 'model__selection').select('random').run()
                self.assertFalse(app.exception, str(app.exception))
                self.assertFalse(app.error, str(app.error))


if __name__ == '__main__':
    unittest.main()
